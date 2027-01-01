# Offset edge loops

This document describes the **offset-edge-loops** operation: BMesh's
"lay a parallel edge loop down on each side of a selected edge loop, *changing
only topology*" tool. It is the topology kernel under the editor's "Offset Edge
Loops" / "Offset Edge Slide" command. Hand it a connected run of edges (an edge
loop, or any edge selection), and it inserts the new wireframe that *would*
flank that selection — one parallel rail on each side — without moving anything:
the new verts and the new loops lie on the selection until a follow-up edge-slide
pushes them apart.

That last point is the operator's defining restriction and the source of most of its
subtlety. **Offset-edge-loops never displaces a vertex.** It creates two kinds of
vert, and both lie on a vert of the selection. A cut vert is dropped onto an
existing edge at its selection end (parameter `t = 1.0` measured from the far
endpoint, §3.3). An inserted rail vert comes from a face split and takes the
position of the selection vert it stands for (§3.4, Case B). The new loop is
therefore *coincident* with the selection it flanks. The operator's entire job is to
install the **connectivity** of the offset rails; positioning them is left to a
separate edge-slide pass that the caller runs afterwards. An A/B comparison
therefore pins **topology and incidence**, not vertex displacement — the new verts
sit on top of old ones until slid (see §8).

Unlike a true loop-cut ([`SUBDIVIDE_EDGERING.md`](SUBDIVIDE_EDGERING.md), which
cuts *across* a ring of quads and slides the cut to a parameter), offset-edge-loops
runs *alongside* the selection: it splits the **transverse** edges that cross the
selected loop, then re-splits the faces those edges border so each flanking rail
becomes a real edge loop. The two operations are duals — loop-cut adds a loop
perpendicular to a face ring; offset adds loops parallel to an edge run — and they
share the per-face split machinery of
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8 (the
split-edge-make-vert and split-face-make-edge Euler operators, exposed as
`BM_edge_split` / `BM_face_split` / `BM_face_split_n`).

---

## 1. Parameters

| Slot | Direction | Type | Default | Meaning |
|---|---|---|---|---|
| `edges` | in | edge list | (required) | The edge selection to flank. Typically a connected edge loop, but any edge subset is accepted; the operator works on whatever transverse junctions the selection creates (§3.1). Its order fixes the order of the cuts (§3.2). |
| `use_cap_endpoint` | in | bool | `false` | Controls what happens at the **open ends** of the selection. When `true`, the parallel rails are carried around the endpoint, capping the loop with a short connecting edge. When `false`, the endpoint is left open — the rails stop at the junction, and every cut without a rail is healed, on wire edges in the middle of the selection too (§5). |
| `edges.out` | out | edge list | — | The segments of the inserted rails and, when `use_cap_endpoint`, the cap edges, each once and in storage order (§3.5). This is the operator's only output buffer. |

There is **no cut-count slot.** A single invocation inserts exactly **one
parallel rail on each flanked side** of the selection. The editor's "number of
cuts" control is realised by *re-invoking* the operator (or by a separate
loop-cut pass), not by a parameter here — the BMOP itself is the one-loop
primitive. An implementor reproducing a multi-loop offset composes repeated
single-loop offsets; the per-invocation contract documented below is the unit of
parity.

There is **no offset-distance / factor slot either**, for the reason given in the
introduction: the operator changes topology only and places every new vert at
`t = 1.0` on its host edge. Distance is a downstream edge-slide concern.

---

## 2. The structural picture

Take a 3×3 grid of quads, which has four rows of four verts, and select the three
edges of one interior row (drawn `=`). The operator lays one rail on each side of the row.
Each rail has four verts, one on each vert of the row, and three segments.

```
   before, = selected:             after, · = new vert:

   o---o---o---o                   o---o---o---o
   |   |   |   |                   |   |   |   |
   o---o---o---o                   o---o---o---o
   |   |   |   |                   |   |   |   |
   |   |   |   |                   ·---·---·---·   <- upper rail
   |   |   |   |                   |   |   |   |
   o===o===o===o                   o===o===o===o   <- the selected row
   |   |   |   |                   |   |   |   |
   |   |   |   |                   ·---·---·---·   <- lower rail
   |   |   |   |                   |   |   |   |
   o---o---o---o                   o---o---o---o
```

Only the drawing separates the rails from the row. Each `·` lies on the `o` of the row
that it is joined to, to within the rounding of §3.3.

The row has two untagged edges at each of its four verts, so there are 8 cuts. Each of the
6 quads beside the row is split once. By §4, the 16 verts, 24 edges and 9 faces become 24
verts, 38 edges and 15 faces.

Each **transverse** edge — a `|` edge that *crosses* the selected run, i.e. an
untagged edge incident to a vert that the selection also touches — is split at each
end that lies on the selection, dropping a new vert (`·`) onto it there. The faces
those transverse edges border are then re-split so the new verts are joined into a
continuous rail running parallel to the selection. The selected edges themselves
keep their identity and position; the rails are laid **coincident** with the
selection — one new rail vert on top of each selection vert — and are separated from
it only by the follow-up edge-slide.

The reason the operator only cares about a special subset of verts is junction
geometry. Consider one selected vert and the edges around it:

```
        untagged (transverse)
              |
              |
   tagged ----o---- tagged        a "mixed" vert: incident to both a
   (selected) |     (selected)    tagged edge and an untagged edge.
              |                    This is where a rail must turn off
           untagged                the selection.
```

A vert all of whose incident edges are tagged (a purely *interior* selection
vert) needs no rail turn-off there; a vert with no tagged edge is not on the
selection at all. Only a **mixed** vert — one touching *both* a tagged and an
untagged edge — is a junction where the parallel rail must branch off the
selection. These mixed verts are the operator's working set (§3.1).

---

## 3. The algorithm

The operator runs in four phases over the selection: tag and collect, filter to
mixed verts, split the transverse edges, then re-split the touched faces into
rails. When `use_cap_endpoint` is false, a fifth phase heals the cuts that got no rail
and deletes the duplicate faces this leaves on the healed edges (§5).

A single bit of bookkeeping threads through all phases: **new verts are
detected by index.** Before any surgery the operator refreshes every existing
vert's index and the freshly-created verts are left with the sentinel index
`-1`. Throughout the later phases, "is this vert one I just made?" is answered by
"is its index `-1`?" — there is no separate flag for it. An implementor needs an
equivalent "newly created this call" marker on verts.

### 3.1 Phase 1 — tag the selection, collect candidate verts

Clear the working tag on all verts, edges, and faces. Walk the `edges` input;
for each selected edge, set its tag and push its endpoints onto a candidate
list, the first stored end before the second. A vert already on the list is not
pushed again. After this pass the candidate list is every vert touched by the
selection, and every selected edge carries the tag. The order of the list matters
later (§3.2), so keep it.

### 3.2 Phase 2 — filter to mixed (junction) verts

Walk the candidate list from the front. Keep a vert if it has both a tagged and an
untagged edge, and drop it otherwise. A vert with only tagged edges is interior to
the selection. The verts kept are the **mixed verts** of §2, the junctions where a
rail turns off the selection.

**Order.** Dropping a vert moves the last vert of the list into its place. Every
other vert keeps its position, and the walk goes on to the next position. It does
not test the vert that was just moved in, so a vert with only tagged edges can stay
on the list. That vert is harmless: it has no edge to cut, and no corner at it
matches a case of §3.4.

The list in its final order is the order in which verts are visited in §3.3, §3.4
and §5. Two results depend on it: which of two rows cuts an edge between them first
(§3.3), and which part of a face between two rows keeps the input face (§3.4).

For example, take a 3 × 3 grid with verts numbered along each row from 0. Select
0–1, then 0–4, then the rows 4–7 and 8–11. Vert 0 has two edges, both selected, so
it is dropped, and the last vert on the list, 11, takes the first position. Edge
7–11 is then cut at 11 before it is cut at 7. Edges 4–8, 5–9 and 6–10 are cut at the
first row before the second.

If, after filtering, no mixed vert remains (the selection had no transverse
edges at all — e.g. it was a closed loop bounding nothing, or an isolated wire
run), the operator has nothing to flank and returns the mesh unchanged.

### 3.3 Phase 3 — split the transverse edges

For each mixed vert `v`, walk its incident edges again:

- For each **untagged** (transverse) edge `e` at `v`: tag every face incident to
  `e` (these are the faces a rail will cross, marked for the re-split phase),
  then split `e` at parameter `t = 1.0` measured *from `v`'s far endpoint* — i.e.
  the new vert lands at `v`'s position, coincident with `v`. This is the
  split-edge-make-vert Euler operator of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8: `e` keeps one
  half, a new edge takes the other half, and a new vert (index `-1`) is inserted.
  Because `t = 1.0` from the far end, the new vert is positioned *on top of* `v`
  — this is the "topology only, no displacement" property (the introduction): the
  rail is laid coincident and slid later.

  Coincident here means to within rounding. The cut computes each coordinate of
  the new vert as `far + (row - far)` in single precision, where `far` is the far
  endpoint's coordinate and `row` is `v`'s, and no later step replaces the result.
  With `far = 1000.1` and `row = 0.1`, the difference rounds to `-1000.0` and the
  new coordinate is `0.099975586`. Do not write `v`'s position over it.

  The new vert takes its stored normal and its flags, except selection, from the
  far endpoint, because the cut is measured from there. Its layers come from `v`
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10, §10.1).
  The copied normal does not reach the caller: the operator carries the
  normals-refresh flag, so every vert's normal is recomputed when it returns
  ([`../BMESH.md`](../BMESH.md) §11.3).
- For each **tagged** edge at `v`: leave it alone, but count it.

The tagged-edge count per mixed vert distinguishes a **through junction** (two or
more tagged edges — the selection passes straight through `v`) from an
**endpoint junction** (exactly one tagged edge — the selection *ends* at `v`).
Mark endpoint junctions; they drive the cap logic in §5.

**An edge between two selected rows is cut twice**, once from each end. All the
edges at one mixed vert are cut before the next vert on the list is visited. Let `a`
be the end visited first and `b` the other:

1. At `a`, the far endpoint is `b`. The new vert `a'` lies at `b + (a - b)` and
   copies `b`'s stored normal and its flags except selection.
2. At `b`, the edge that reaches `b` now runs to `a'`, so `a'` is the far endpoint.
   The new vert `b'` lies at `a' + (b - a')` and copies the stored normal and flags
   of `a'`, which are `b`'s.

The edge becomes `a – a' – b' – b`. Both new verts are hidden if `b`, the end
visited second, is hidden, and `a`'s flags and normal reach neither. The order also
shows in the positions where the cuts round. With the ends at 1000.1 and -1000.7,
visiting 1000.1 first leaves the new verts at 1000.10004 and -1000.7. Visiting
-1000.7 first leaves them at 1000.1 and -1000.7001.

After this phase every transverse edge incident to a mixed vert has a new vert
beside that mixed vert, and every face on such an edge is tagged.

### 3.4 Phase 4 — re-split the touched faces into rails

Visit the mixed verts in the order of §3.2. At each one, visit its corners. Let `l`
be the corner's loop and `f` its face. If `f` is tagged and does not have exactly
three corners, the corners beside `l` decide what happens:

```rust
for vert in mixed_verts {
    for l in corners_at(vert) {
        let f = l.face;
        if !f.tagged || f.len == 3 {
            continue;
        }
        if l.next.vert.is_new && l.prev.vert.is_new {
            // Case A. `f` keeps the triangle at `vert`. No tag changes.
            if use_cap_endpoint || !vert.is_endpoint {
                output.insert(split_face(f, from: l.prev, to: l.next, reuse_existing_edge: true));
            }
        } else if f.len > 4 && l.next.vert.is_new && l.prev.edge.selected {
            // Case B. `f` keeps the part along the row.
            let mut row = l.prev;
            let mut inner = vec![];
            while !row.prev.vert.is_new {
                inner.push(row.vert.position);
                row = row.prev;
            }
            if inner.is_empty() {
                let rail = split_face(f, from: row.prev, to: l.next, reuse_existing_edge: true);
                output.insert(rail);
            } else {
                inner.reverse();
                output.extend(split_face_n(f, from: row.prev, to: l.next, via: inner));
            }
            f.tagged = false;
        }
        // Any other corner: no split, and `f` stays tagged.
    }
}
```

A corner's `edge` runs from it to the next corner of the face. An edge is in `output`
once, however often it is inserted.

**Which edge a split uses.** `split_face` is the mid-level face split, and it returns
the splitting edge. It is called with the reuse flag set, so an edge that already
joins the two ends becomes the splitting edge
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.1). It goes into
`output` like a new one. `split_face_n` is the n-point split, which has no such flag. It
always makes its own edges, and every segment goes into `output`. Its steps are in
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.2. It returns the new face
and that face's loop at `r0'`. The rail is the edges of that loop and the `k - 1` loops
after it; `split_face_n` in the code above stands for the split and this walk.

Reuse happens when two faces need a rail between the same two verts. Take two quads
back to back on the same four edges, with one edge selected. Each quad is Case B with
`k = 1`. The first split makes the rail and the second uses it, so the result has 6
verts, 7 edges and 4 faces, and the rail has four loops. With two adjacent edges
selected, `k = 2` and each quad gets a rail of its own through its own inserted vert: 8
verts, 10 edges and 4 faces.

**The input face and its tag.** A split from `l_a` to `l_b` leaves the input face
with the boundary that runs from `l_a` forward to `l_b`, and the new face with the
rest ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Both cases
split from the earlier corner to the later one around `l`, so the input face always
keeps the part that holds `l`: the triangle in Case A, and the part along the row in
Case B. Three results follow.

- **Tags.** The new face copies the input face's tag, so it is tagged. Only Case B
  clears a tag, and only on the input face, after the split. The new face stays
  tagged, so a later mixed vert on it can split it again. The triangle that Case A
  leaves stays tagged too. It is the only face the three-corner test skips: a tagged
  face has a cut edge, so it has at least four corners when this phase starts.
- **Selection.** The new face is never selected. If the face was selected before the
  operator ran, the part that holds `l` stays selected and the rest does not.
- **Iteration.** The corner at `vert` stays in the input face, so a split neither adds
  a corner at `vert` nor removes one.

A corner that causes no split must not clear the tag either. Three kinds do not: a
corner in the middle of the row, with an old vert on both sides; the corner where the
row starts, with a new vert before it and an old one after; and a Case A corner at an
open end (§5). Another corner of the same face may still have a split to make.

**Case A: the face touches the row only at `vert`.** Both edges of `f` at `vert` leave
the selection, so both were cut and both neighbours of `l` are new. The split runs from
`l.prev` to `l.next` and cuts the corner off. This happens on the outer side of a turn
in the row and round the end of a row.

Below, `f` was a quad `vert, p, o, q` before the cuts. With `l.next` on the edge to `p` and
`l.prev` on the edge to `q` it has six corners. The input face keeps the triangle
`l.prev, vert, l.next`, and the new face has the other five corners. A triangle has five
corners before its first split and leaves a new face with four. Both cuts lie on `vert` and
are drawn apart from it.

```
   before:                          after:

   vert -- l.next ---- p            vert -- l.next ---- p
     |                 |              | input /         |
     |                 |              |     /           |
   l.prev      f       |    --->    l.prev     new      |
     |                 |              |                 |
     |                 |              |                 |
     q --------------- o              q --------------- o
```

**Case B: the row runs along a side of the face.** Name the side's verts `r0, r1, …,
rk` in the direction of `f`'s loop cycle. The edges of `f` that leave the row at `r0`
and `rk` were both cut, so the cycle reads

```
   … → r0' → r0 → r1 → … → rk → rk' → …          (' marks a new vert)
```

The split is made at `rk`, the only one of these verts with a new vert after it and a
selected edge before it. The walk starts at the corner before `rk` and goes backwards.
It collects the positions of old verts and stops at the vert whose previous corner is
new, which is `r0`. That vert's position is not collected. The walk therefore collects
`r(k-1), …, r1`, and the split runs from `r0'` to `rk'` through those points in the
order `r1, …, r(k-1)`. When `k = 1` it collects nothing, and the split is the plain one
with the reuse flag.

The rail is the chain `r0' → r1' → … → r(k-1)' → rk'`. It has `k` segments. The new
verts `r1' … r(k-1)'` come from the face split and have exactly the positions of `r1 …
r(k-1)`. The two ends come from §3.3 and lie on `r0` and `rk` to within its rounding.
A rail of one edge from `r0'` to `rk'` would have `k - 1` verts and `k - 1` edges too
few.

[![The split inserts r1' and r2' between r0' and r3'. The input face f stays along the row from r0 to r3.](../assets/illustrations/offset-rail-light.webp)](../assets/illustrations/offset-rail-light.webp)

*The heavy rail joins the existing cuts `r0'` and `r3'` through the
two new vertices `r1'` and `r2'`. The input face `f` stays along
the row. The new face borders `a–b`. The drawing separates the
primed points from their originals. Follow the dashes to the
rings on the row. Only the two ends have solid edges to the row.*

<details markdown>
<summary>Text diagram</summary>

```
   f before the split, k = 3:            after:

   r0 === r1 === r2 === r3               r0 === r1 === r2 === r3
   |                     |               |     input face      |
   r0'                   r3'    ---->    r0' -- r1' -- r2' -- r3'
   |                     |               |      new face       |
   a ------------------- b               a ------------------- b
```

</details>

**All sides selected but one.** The two cuts are then on the same side of `f` and are
adjacent corners: `rk'` is followed by `r0'`. The n-point split accepts adjacent corners.
Since `r0'` follows `rk'`, the input face keeps the `k + 1` row verts, both cuts and the
`k - 1` inserted verts. The new face has only the two cuts and the inserted verts, `k + 1`
corners in all, and no original vert.

```
   triangle, k = 2:                 after, primed verts drawn apart:

        r1                                 r1
       /  \                               /  \
      /    \             --->            / r1' \       input face: r0 r1 r2 r2' r1' r0'
     /  f   \                           / /   \ \      new face:   r0' r1' r2'
   r0-r0'-r2'-r2                      r0-r0'---r2'-r2
```

An unattached triangle ends with 6 verts, 7 edges and 2 faces, and a quad with three
selected sides with 8 verts, 9 edges and 2 faces. Capped and open ends give the same mesh,
because the rail uses both cuts.

**Places of the inserted verts.** They are made in the order `r1', …, r(k-1)'`, and the
rail edges in order from `r0'`. The n-point split also takes slots for a temporary copy of
`f` and frees them again. The next split in the same run reuses those slots, so follow the
slot order of §8.3.2 there if the places of elements must match.

A quad along a straight row is Case B: its two edges off the row are cut, so it has
six corners, and `k = 1`. So is a triangle along the row, with five corners. The split
leaves the triangle a quad at the row and a smaller triangle at its third vert.

**A face between two rows** is split once for each row. A quad with one edge on row
`a0–a1` and the opposite edge on row `b0–b1` has eight corners after §3.3. Suppose the
split for row `a` comes first:

[![The rail from a0' to a1' leaves f at row a and creates the six-corner face g.](../assets/illustrations/offset-rows-first-light.webp)](../assets/illustrations/offset-rows-first-light.webp)

*The first rail joins `a0'` to `a1'`. The text diagram marks
the original face `f` with an asterisk after the split. Each
primed vertex lies on its original here. The drawing separates
them and links each primed dot to the ring around its original
with bent dashes.*

<details markdown>
<summary>Text diagram</summary>

```
   a0 === a1          a0 === a1
   |       |          |  f*   |
   a0'     a1'        a0' - a1'
   |   f   |    -->   |       |
   b0'     b1'        b0'  g  b1'
   |       |          |       |
   b0 === b1          b0 === b1

   * keeps the input face
```

</details>

[![The second rail leaves g at row b and creates h between the rails. Face f stays at row a.](../assets/illustrations/offset-rows-second-light.webp)](../assets/illustrations/offset-rows-second-light.webp)

*The upper view repeats the result of the first split.
The heavy edge from `b0'` to `b1'` splits `g`. The gaps between
primed vertices and their originals exist only in the drawing.
Follow the bent dashes to the rings at the original positions.*

<details markdown>
<summary>Text diagram</summary>

```
   a0 === a1          a0 === a1
   |  f*   |          |  f*   |
   a0' - a1'          a0' - a1'
   |       |    -->   |  h    |
   b0'  g  b1'        b0' - b1'
   |       |          |  g    |
   b0 === b1          b0 === b1

   * keeps the input face
```

</details>

The first split leaves the input face `f` at row `a`, without its tag, and makes the
tagged face `g` with six corners. The split at row `b` acts on `g` and leaves it at row
`b`, without its tag. The new face `h` between the two rails is still tagged, but no
mixed vert is on it. If `f` was selected, only the part at row `a` stays selected. Which
row comes first depends on the order of §3.2: it is the row whose `rk` in this face is
visited first.

The same rule covers a face with more than one Case A corner, or with both cases. Each
corner is cut off the face that holds it at that point.

**No walk in the other direction.** A corner with a new vert before it and the row after
it is `r0` of its side. It is skipped, because `rk` of the same side is also a mixed vert
and makes the split.

### 3.5 Output

`edges.out` lists the edges that the splits of §3.4 put in `output`: the rail segments,
and the cap edges when capping. An edge that two splits share is listed once. The edges
that the cuts of §3.3 made are not listed, and no vert or face is. The new verts are
reachable from the new edges.

**Order.** The list is in the mesh's edge storage order when the operator returns, after
the cleanup of §5 ([`../BMESH.md`](../BMESH.md) §3, *Storage order*). It does not follow
the order in which the rails were laid, and the order of `edges` matters only through the
slots that the new edges take. The two orders agree on a mesh with no free edge slots in
which no split has `k > 1`. They can differ

- if the mesh had free edge slots, since the first new edge takes the one freed last;
- after a split with `k > 1`, even in a mesh that had none. Its temporary copy of the face
  frees one edge slot per corner
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.2). A later split with
  `k = 1` takes the slot freed last. One with `k > 1` first puts its own temporary copy in
  the free slots, and its rail takes the slots that come next.

The cleanup removes no listed edge. It frees the slots of the short pieces it removes
(§5.2), and no edge is made after that.

---

## 4. Element deltas

Count the cuts of §3.3 and the face splits of §3.4:

| Step | Verts | Edges | Faces |
|---|---|---|---|
| Each cut | +1 | +1 | — |
| Case A split, or Case B with `k = 1` | — | +1 | +1 |
| Case B split, `k > 1` selected edges on the side | +(`k` - 1) | +`k` | +1 |
| A split that uses an existing edge (§3.4) | — | — | +1 |
| Each cut the cleanup heals (§5.1) | -1 | -1 | — |
| Each duplicate face the cleanup deletes (§5.3) | — | — | -1 |

An edge between two rows has two cuts. A face is split once for each row along one of
its sides and once for each corner cut off it. A rail along a side of `k` edges has
`k + 1` verts, of which two are cut verts, shared with the faces across the cut edges.

For example, a 3 × 3 grid has 16 verts, 24 edges and 9 faces. With its two inner rows
selected there are 16 cuts, 4 at each of 4 row sides, and 12 splits with `k = 1`: one in
each of the 6 outer quads and two in each of the 3 between the rows. The result has 32
verts, 24 + 16 + 12 = 52 edges and 21 faces.

When one flanking side is a single n-gon instead of a band of quads, that side
still has `k+1` rail verts and `k` rail segments, although only one face is split.
Compare the **incidence structure** rather than a count: each rail is a connected
run of edges parallel to the selection, with a new vert on every vert of the row it
follows, and each face is split once per rail through it (§8).

A through junction crossed on both sides contributes its splits on both sides; an
endpoint junction contributes a cap or an open end per §5.

---

## 5. Endpoint caps (`use_cap_endpoint`)

An **endpoint junction** is a mixed vert with exactly one selected edge (§3.3). The
parameter decides what happens in the faces round it that have no selected edge there:

- **`true`: cap the end.** The Case A split of §3.4 runs in each of these faces. Each
  split adds one cap edge or uses one already there (§3.4), and together the cap edges
  join the two rails round the end.
  No cut is healed anywhere in the mesh.
- **`false` (default): leave the end open.** Case A is skipped at endpoint junctions and
  the face keeps its tag. Case A still runs at every through junction. After §3.4 a
  cleanup heals every cut that got no rail.

Below, the selected edge `===` ends at `v`, and `u`, `r` and `d` are the cuts on the
three other edges at `v`. They lie on `v` and are drawn apart from it.

[![With the cap, u–r–d joins the rails around v. Without it, one healed edge runs from v to the right boundary.](../assets/illustrations/offset-caps-light.webp)](../assets/illustrations/offset-caps-light.webp)

*The heavy selected edge ends at `v`. With `use_cap_endpoint = true`,
the cap joins `u` to `d` through `r`. The two triangles share `v–r`.
With `false`, healing removes `r` and the rails end separately at
`u` and `d`. Only the drawing separates the cuts. Follow the bent
dashes from each cut to the ring at its position on the selection.*

<details markdown>
<summary>Text diagram</summary>

```
   use_cap_endpoint = true          use_cap_endpoint = false

   o-------o-------o                o-------o-------o
   |       |       |                |       |       |
   ·-------u       |                ·-------u       |
   |       | \     |                |       |       |
   o=======v--r----o                o=======v-------o
   |       | /     |                |       |       |
   ·-------d       |                ·-------d       |
   |       |       |                |       |       |
   o-------o-------o                o-------o-------o

   u-r and r-d are cap edges        r is healed, u and d stay
```

</details>

An end on the mesh boundary can have no face without a selected edge. It then has
nothing to cap, and no cut to heal unless a wire edge meets it.

### 5.1 Which cuts are healed, and in what order

The cleanup visits every mixed vert in the order of §3.2, through junctions included:

```rust
if !use_cap_endpoint {
    for v in mixed_verts {
        let mut unused = vec![];
        for edge in disk_edges(v) {             // from v's disk anchor
            let cut = edge.other_vert(v);
            if cut.is_new && cut.edge_count() == 2 {
                unused.push((edge, cut));
            }
        }
        while let Some((edge, cut)) = unused.pop() {   // last found, first healed
            heal(edge, cut);
        }
    }
}
```

`is_new` is the marker of §3. Finish the walk round `v` before healing, because healing
changes `v`'s disk. Healing at one mixed vert never changes the list of another.

A rail or cap edge is a third edge at a cut, so an edge count of two means that no split
ended there. No other condition applies: the flags of the elements and the kind of
junction are not tested. The count gives these cases:

| Edge at `v` that was cut | Endpoint junction | Through junction |
|---|---|---|
| Wire edge | healed | healed |
| Edge with a face that has a selected edge at `v` | stays, on a rail | stays, on a rail |
| Edge with faces, none of which has a selected edge at `v` | healed | stays, on a Case A edge |

A wire edge is healed even if `v` has faces on other edges. A wire edge between two rows
has two cuts, and each is healed when its own row vert is visited.

### 5.2 What a healed edge keeps

`heal` is the join-edge-kill-vert operator
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.2). It removes `cut` and
the short piece `edge`, which joins `cut` to `v`. The far piece is moved from `cut` to
`v` and stays.

- **Edge.** The short piece is the input edge, and the far piece is the one the cut
  created. The healed edge is therefore a new element, and the input edge's handle is
  dead. It has the input edge's flags and layers, which the cut copied to it.
- **Stored ends.** The first end is the far vert and the second is `v`, whatever the
  order in the input edge. An edge cut from both ends keeps its middle piece, whose
  first end is the row vert visited first.
- **Disk order.** The healed edge goes last in `v`'s disk, and the short piece is then
  taken out. Several cuts healed at `v` leave their edges in the reverse of the order in
  which they were found. For example, take a wire row 0–1–2 and wire edges 1–3 and 1–4,
  built in that order. The disk of 1 runs to 0, 2, 3, 4 before the operator and to
  0, 2, 4, 3 after it. Healing does not change the far vert's disk. The far piece keeps the
  place its cut gave it there, which was last at that time.
- **Vert.** `v` keeps its position, flags and layers. Nothing is copied from `cut`.
- **Corners.** Each face on the edge loses one corner. In a face that runs from `v` to
  `cut`, the corner at `v` is freed and the corner at `cut` becomes the corner at `v`. It
  holds the same values (§7). In a face that runs the other way, the corner at `cut` is
  freed. If the freed corner was the face's first, the next corner becomes the first.

The join does not look for another edge between the same two verts, or for a face with
fewer than three corners.

### 5.3 Duplicate faces

Each join also deletes duplicate faces, before the next cut is healed:

1. Before the join, list the faces on the short piece in radial order, forward from its
   radial entry ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.2).
   There is one entry per corner on the piece, so a face that uses the edge twice is
   listed twice.
2. Do the join.
3. Go through the list from its end to its start. Skip an entry whose face is already
   deleted. Delete a face if it has a double in the mesh as it is then.

**A double** is a face with the same number of corners and the same edges in the same
cyclic order. The two first corners can differ. Flags, layers and materials are not
compared. The test looks at the first edge of the listed face, and tries one direction
for each other corner on that edge with a face of the same length:

- If the two corners on the edge start at the same vert, compare the faces forwards.
- Otherwise compare the listed face backwards with the other forwards.

This finds a double of either winding, with one exception: if all the edges join the
same two verts, two faces can match only in the direction that is not tried. Both are
then kept. Take four parallel edges between `a` and `b`, one face that runs along them as
1, 2, 3, 4 from `a`, and one that runs as 1, 4, 3, 2 from `a`. Both start edge 1 at `a`,
so they are compared forwards, and edge 2 is not edge 4.

Compare edges and not verts: a quad 0–2–1–3 is no double of 0–1–2–3, and neither is a
second quad 0–1–2–3 that uses a parallel edge between 1 and 2.

**A face listed twice.** BMesh has no skip in step 3. It reads the freed face if the
first of two entries deleted it, so its result is undefined. This happens to a face that
runs out along a chain of edges and back along the same ones: it matches itself, and it
is listed twice. The skip is a port's own safe choice, and with it such a face is deleted
once. There is no BMesh result to match.

**Which face stays.** Every double of a listed face is on the healed edge, so it is on
the list too. In each set of doubles, the one listed first is tested last. By then the
test finds no double of it, and it stays. It keeps its own winding, first corner, flags
and layers.

**What else stays.** Deleting a face deletes its corners only. Its edges and verts stay,
including edges left with no face. Doubles that are on no healed edge are not tested, so
two quads back to back with one of their own edges selected keep both copies (§3.4).

This can delete faces that the input had. Take two quads back to back on the same four
edges, and a selected wire edge that ends at one of their corners. Both edges of the
quads at that corner are cut, and neither quad is split. Once the first cut is healed,
the two quads have the same five edges, and one is deleted. The result has 5 verts,
5 edges and 1 face, and the quad built first is left. With three such quads the one
built second is left: the short piece lists them as second, third, first.

### 5.4 When the parameter has no effect

A selection with no endpoint junction and no unselected wire edge at a mixed vert, such
as a closed loop on a grid, gives the same mesh under both values. It cannot serve as the
parameter's contrast (§8).

---

## 6. Degenerate and edge cases

- **Empty edge set.** No edge is tagged, no candidate vert is collected, the
  mixed-vert set is empty, and the operator returns the mesh unchanged with an
  empty `edges.out`.
- **No mixed verts (selection has no transverse edges).** If every candidate
  vert sees only tagged edges — e.g. the selection is a closed loop that bounds
  no faces on the offset side, or an isolated wire run with no crossing edges —
  the §3.2 filter empties the working set and the operator returns unchanged
  (the §3.2 early-out). There is nothing to flank.
- **A selected wire edge (no incident faces).** Its endpoints can still be mixed
  verts (if a transverse *faced* edge meets them), in which case the transverse
  edges are split as usual; but a wire edge contributes no face to the §3.4
  re-split, so no rail segment crosses it.
- **An unselected wire edge at a mixed vert.** It is cut like any other edge and gets no
  rail. With `use_cap_endpoint = true` the cut stays. With `false` it is healed, in the
  middle of a row as well as at an end (§5.1). A mesh of wire edges alone thus comes back
  with the same verts and connections, but each healed edge is a new element (§5.2).
- **Triangle along the selection.** Its two edges off the row are cut, so it has five
  corners and takes Case B (§3.4). A triangle that touches the row at one vert has four
  or more corners after the cuts and takes Case A there.
- **Long side.** A face with several selected edges in a row along one side gets one
  n-point split, with one inserted vert per interior vert of the side (§3.4, Case B).
- **Non-manifold transverse edge** (a transverse edge with three or more
  incident faces). The split-edge-make-vert step is radial-cycle-preserving and
  splits it like any other (§3.3); each radial face is then a candidate for the
  §3.4 re-split. The rail crosses every radial face that the §3.4 dispatch
  selects; the operator does not special-case the spine beyond the standard
  per-face split. (This is a lightly-exercised corner — see §8 for the matrix
  note.)
- **Selection that is a single isolated edge** with no transverse edges at its
  endpoints (both endpoints purely on tagged edges, which for a lone edge means
  both are degree-1). No mixed vert survives the §3.2 filter, so the operator is
  a no-op — there is nothing alongside to offset.

---

## 7. Attribute interpolation

**Vert that cuts an edge (§3.3).** The cut is at `t = 1.0` from the far endpoint. At that
factor the edge split copies every vertex layer from the row vert, and blends none
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1). The corner layers
that interpolate are blended, with weight 1 on the corner at the row vert and 0 on the
corner at the far endpoint.

**Rail edges.** The face splits are given no example edge, so a new rail edge has default
layers and only the smooth flag
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). An existing edge that
a split uses keeps its own layers and flags.

**Layers that do not interpolate.** These are copied, and the two kinds of new vert copy
from different places:

- **Vert that cuts an edge (§3.3).** The vert copies the selection vert it lies on.
  The split is measured from the transverse edge's far endpoint, so this is the
  `t >= 1` case of
  [`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §10.1. Each new
  corner copies the corner before it in its own face. In a face that runs along
  the edge away from the selection vert, that is the corner at the selection vert.
  In a face that runs toward it, it is the corner at the edge's far endpoint.
- **Interior rail vert (§3.4, Case B).** The n-point face split copies the vert the
  split ends at, `rk'`, which holds the layers of `rk`. Every interior rail vert of the
  chain therefore holds `rk`'s value, not the value of the row vert it lies on. Its corner
  in the input face copies the corner of `f` at `rk`. Its corner in the new face copies the
  corner at `r0'`, which holds the value of `f`'s corner at the far end of the edge that
  was cut at `r0`. With all sides selected but one, that far end is `rk`.

**Layers that interpolate on an interior rail vert.** The n-point split blends them from
the face as it was before the split, at the vert's position
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3.2). The interior rail
vert `ri'` lies exactly on the corner `ri` of that face, so `ri` has weight 1 and every
other corner 0. Run the blend all the same: at weight 1 it is not a copy in every layer
([`../BMESH.md`](../BMESH.md) §10.1.4). Both of its corners are blended with the same
weights. The exception is a
face whose flattened outline touches itself at `ri`
([`../BMESH.md`](../BMESH.md) §10.1.3), where the values can come from other corners. The
operator writes nothing over these values afterwards.

**Flags and normals.** An interior rail vert copies the flags of `rk'`, except selection.
Those came from the far endpoint of the edge cut at `rk` (§3.3), so `ri'` is hidden if that
endpoint is hidden. An edge cut at both ends, as when all sides are selected but one, gives
both of its cuts the flags of the end visited second. The refresh on return replaces the
copied normal.

For example, a hexagon with corners `3, 2, 1, 0, 8, 9` has the row 0–1–2–3 on three of its
sides. The cuts are on edges 0–8 and 3–9, and `r0 = 3`, `rk = 0`. The two inserted verts
lie on 2 and 1:

| On the inserted vert at 1 | Taken from |
|---|---|
| Position, vertex layers that interpolate | vert 1 |
| Other vertex layers | vert 0 |
| Hidden flag | vert 8 |
| Corner layers that interpolate, in both faces | the hexagon's corner at 1 |
| Other corner layers, at the row | the hexagon's corner at 0 |
| Other corner layers, off the row | the hexagon's corner at 9 |

As elsewhere, an A/B test that decorates the fixture with a UV (or other CD)
layer only pins the interpolation axis if
[`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)'s canonical form (i.e.
`bmesh-compat-tests/src/canonical.rs`) actually compares that layer kind;
otherwise the comparison pins topology only.

---

## 8. Equivalence and testing

Two offset-edge-loops implementations are compatible if, for every
`(edges, use_cap_endpoint)` pair and every input mesh, the post-offset meshes are
**isomorphic per [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md)** modulo:

- **Element identity.** The canonical comparison does not see which half of each
  split edge keeps the input edge's handle, or which side of a face split is the "new"
  face. The side that keeps the input face still shows in the face selection, and the
  order of the cuts in the new verts' hidden flags (§3.3, §3.4). `edges.out` has a fixed
  order too (§3.5). Compare those directly, the output as a list, by slot, on a mesh with
  free edge slots. What the canonical comparison pins is the **incidence**: the set of rail
  verts (each coincident with its selection vert), the rail edges' connectivity,
  and every touched face's loop-cycle membership after the splits.
- **Coincident placement.** A cut vert lands at `t = 1.0` on its host edge, on top
  of the selection vert it flanks. An inserted rail vert has its selection vert's
  position exactly. The canonical position comparison
  sees a new vert at an existing vert's coordinates, or a cut vert off them by the
  rounding of §3.3. This is expected, since the rail is laid coincident and only slid by
  a later pass. Tests pin topology and incidence, **not** a non-trivial displacement (there is
  none, §1).
- **Cap presence under the parameter.** The contrast for `use_cap_endpoint` is
  whether the cap edges exist: `true` joins the two rails round the open end;
  `false` skips the split and heals the cut between them, leaving the rails open. A
  backend that ignored the flag would produce one of the two regardless and fail the
  other's fixture.

**Oracle requirement (FFI).** Offset-edge-loops has no faithful proxy among the
existing shims: it is neither a pure edge split nor a pure loop cut, and its cap
behaviour and transverse-junction filtering are unique to it. The A/B oracle must
call BMesh's dedicated `offset_edgeloops` BMOP directly (a `bms_offset_edgeloops`
shim taking the `edges` buffer and the `use_cap_endpoint` bool, returning — or at
least running — the offset). No combination of `subdivide_edgering`,
`subdivide_edges`, or `bisect_edges` reproduces the rail-with-cap topology.

Strong A/B cases to cover (building on the fixtures in
`bmesh-compat-tests/src/fixtures.rs`):

- **Grid interior row, both rails (headline).** `grid_3x3_faces` (or
  `grid_5x5_faces`), select the interior horizontal edge run. Pins §2 / §3: two
  parallel rails appear, one above and one below the selection; every transverse
  edge gains a coincident vert and every crossed quad is split once (Case B).
- **Two neighbouring rows.** `grid_3x3_faces` with rows 4–7 and 8–11 selected: 32
  verts, 52 edges and 21 faces, with the ends open or capped. Pins the tag on the new
  face (§3.4).
- **Selection order.** The same rows with one of them hidden, listed in either order,
  and with edges 0–1 and 0–4 listed first. Pins the order of the cuts (§3.2, §3.3).
- **Selected faces beside a row.** Pins which part keeps the input face (§3.4).
- **`use_cap_endpoint = true` on an open selection.** Same grid, an interior run
  that *ends* inside the grid (an open-ended selection), `use_cap_endpoint =
  true`. Pins §5: the rails are joined by a cap edge around the endpoint
  junction.
- **`use_cap_endpoint = false` (contrast).** Identical fixture and selection,
  `use_cap_endpoint = false`. Pins §5's open-loop path: the endpoint split is
  suppressed and the cut between the rails healed, so the rails stop open. This is the
  contrast pin that makes the `true` row meaningful — without it a backend that
  always (or never) caps still passes the other case.
- **Closed selected loop (cap-insensitive).** A selection forming a closed loop
  with faces on both sides. Pins that interior/through junctions are split
  identically under both `use_cap_endpoint` values. The flag has no effect here because
  the selection has no endpoint junction and no unselected wire edge at a mixed vert
  (§5.4). This is a cross-check, not a contrast.
- **n-gon along the row (Case B).** A hexagon with three selected edges on one side,
  whose rail needs two inserted verts.
- **Triangle along the row.** Pins that it is split like a quad (§3.4).
- **All sides selected but one.** A triangle with two selected sides and a quad with three,
  with open and capped ends. Pins the split between adjacent corners (§3.4).
- **Data on an inserted rail vert.** The hexagon of §7 with each of 8 and 9 hidden and
  visible. Each inserted vert has the position of a row vert, so find it by its place in
  the face and not by its position.
- **Two quads back to back.** One selected edge, then two adjacent ones. Pins the
  shared rail and the separate ones, and that `edges.out` has a shared rail once
  (§3.4).
- **A wire edge at the row.** In the middle of a row on faces, two at a vert of a wire
  row, one between two rows, and one at an open end, with a contrast that has the ends
  capped. Pins §5.1. The kept piece and the healing order show only in the healed edge's
  storage place, stored ends and disk position (§5.2), which the canonical form ignores.
- **Duplicate faces at an open end.** A selected wire edge that ends at a corner of two
  quads with opposite windings, then of three with the same winding. Pins which one is
  left (§5.3). Two quads that must both stay, one pair on the same corners in another
  order and one pair on parallel edges, pin that edges are compared and not verts. Two
  faces on four parallel edges, in opposite orders from the same vert, pin the one
  direction that is tried.
- **Empty / no-mixed-vert no-ops.** Empty `edges`, and a closed loop bounding no
  faces, both pinning the §6 early-outs (mesh unchanged, empty `edges.out`).
- **Non-manifold transverse edge.** `nonmanifold_book(3)`-style spine as a
  transverse edge, pinning the §6 radial-cycle-preserving split (lightly
  exercised; flag in the matrix).

The headline and cap-contrast rows are the parity-critical pair; the rest broaden
coverage of the §3.4 dispatch and the §6 degenerate paths.

---

## 9. Complexity

For a selection of `E` edges touching `V` candidate verts, of which `M` are mixed:

- **Tag + collect:** O(`E`).
- **Filter:** O(`V` · max edge-degree) — each candidate scans its edge fan once.
- **Transverse splits:** O(`M` · degree) edge splits, each O(1) amortised
  (radial-cycle-preserving local surgery).
- **Face re-splits:** O(`M` · degree) corner tests, each with at most one face
  split. The Case-B walk adds a term linear in the length of the row's side, and
  runs once per side.
- **Cleanup under `use_cap_endpoint = false`:** O(`M` · degree) edge tests, each with
  at most one join. A join on a short piece with `r` corners compares at most `r²` pairs
  of faces if it searches the listed faces only. That gives the same result, because every
  double is on the list (§5.3). A comparison stops at the first edge that differs.
- **Output list:** Sorting an output of `K` elements by slot adds O(`K log K`) (§3.5).

No global search and no fixed-point iteration: a constant number of forward
passes over the selection's local neighbourhood. Persistent allocations are the
candidate-vert stack and the output edge buffer.

---

## 10. Inverse

Offset-edge-loops' inverse is to **dissolve every inserted rail edge and rail
vert**: each rail segment is a §3.4 face-split edge whose removal rejoins the two
fragments ([`DISSOLVE_EDGES.md`](DISSOLVE_EDGES.md)), and each rail vert is a
2-valence edge-pair vert after the rail edges are gone, so dissolving it merges
its transverse halves back into the original transverse edge
([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)). Because the operator only ever splits
(never welds, except the §5 cap cleanup which is itself a dissolve), removing the
edges of `edges.out` and the coincident verts they bound restores the original mesh, with two
exceptions. With `use_cap_endpoint = true` the cuts on wire edges bound no edge of
`edges.out` and must be dissolved as well. With `false`, a duplicate face that the
cleanup deleted (§5.3) does not come back. No face is ever merged
into a new shape: every new face is a fragment of one input face.
