# Weld Verts

This document describes the **weld-verts** operation: the foundational
*vertex-merge primitive* on which the whole "merge geometry" family is built.
Where dissolve-verts ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) removes a
vertex and re-stitches its surrounding fan into one face, weld-verts is
coarser and more general: it takes a **map from source vertices to target
vertices** and, for every entry, makes the source vertex *become* its target —
the source is removed and every edge and face that touched it is rewritten as
though it had been incident at the target all along.

Weld-verts is the shared engine under several higher-level operators that all
reduce to "decide which verts should coincide, then fuse them":

- **remove-doubles** and **find-doubles** build the map (verts within a
  distance threshold map to a chosen survivor) and hand it to weld-verts.
- **pointmerge** maps every selected vert to one shared target point.
- **mirror** / **symmetrize** weld a reflected copy back onto the original at
  the symmetry seam.
- the edge **collapse** operator welds an edge's two endpoints together.

Because all of those delegate here, the contract weld-verts honours — *how*
incident edges and faces are rewritten, *what* happens to edges that become
duplicates or zero-length, *what* happens to faces that lose corners below the
3-side minimum, and *which* element's customdata survives — is the contract
those operators inherit. This document is the single place that contract is
written down.

Weld-verts is, in the operator taxonomy, a *destructive map-driven global
merge*. Unlike the dissolve family it is **not** seeded by a topological
neighbourhood (a fan, a region): the map can pair up arbitrary verts anywhere
in the mesh, including verts that are not connected to each other. The operator
makes no geometric decisions of its own — it does not measure distances or
angles; the *caller* has already decided which verts merge by populating the
map.

---

## 1. Parameters

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `targetmap` | vert → vert map | (required) | Each entry `(v_src → v_tar)` means "weld `v_src` onto `v_tar`": `v_src` is removed and its incidence is transferred to `v_tar`. If several entries have the same key, only one of them is used (§1.1). A vert that appears only as a *value* (a target, never a key) survives untouched. A vert in neither position is left alone entirely. |
| `use_centroid` | bool | `false` | When set, each surviving target is moved to the **centroid** of itself and all the sources that map to it, before any topology surgery. When clear, the target keeps its own position and the sources simply vanish onto it. |

The operator emits no topology output buffer in the cut this document covers;
its visible effect is the absence of every source vert and the rewritten
edges/faces. (BMesh's operator framework additionally flushes selection across
the map and recomputes normals as part of the operator wrapper; those are
framework concerns, not part of the merge algorithm, and a parity
implementation reproduces them at the call-site, not inside the core surgery.)

### 1.1 The map is a relation, not a function on both sides

The map's **keys** are the verts that disappear; its **values** are the verts that survive.
The two sets should be disjoint in well-formed input — see §7 for what happens when a vert
is *both* a key and a value (a chained map). The operator does **not** resolve chains by a
transitive map lookup; each lookup is direct-once. (The edge pass can apply the lookup again
to an edge that it made itself, and so carry the edge along a chain. The face rebuild does
not. See §5.1.1 and §7.) Many keys may share one value (many sources welding onto one
survivor — the centroid-cluster case).

A key can also have several values, one for each entry that names it. The weld uses one of
them for the whole operation and ignores the others. Which one depends on the places of the
key's entries and on the number of entries in the map; it is not always the last. The rule is
in [`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6.1, with entries counted in the order in which they
are put into the map. Choose the value before §3. An ignored value gets no flags, edges or
faces from the key and does not count in a centroid. The value used can be the key itself or
another key, and §7 then applies. A BMesh build with assertions reports a repeated key. It then
stops if it is set to abort on a failed assertion, which is Blender's default for such builds,
and otherwise goes on. A build without assertions does not check.

---

## 2. The structural picture

The simplest non-trivial case: two verts joined by an edge, one welded onto the
other.

```
   before, map { v_src -> v_tar }:        after:

      a ---- v_tar                      a ---- v_tar
               |                              / |
               | {v_tar, v_src}              /  |
               |                            /   |
      b ---- v_src                         b    c
               |
               |                        v_src and the edge {v_tar, v_src}
               c                        are gone. {b, v_src} has become
                                        {b, v_tar}, and {c, v_src} has
                                        become {c, v_tar}. {a, v_tar} is
                                        unchanged.
```

The edge `{v_tar, v_src}` had both its endpoints become `v_tar` after the
weld, so it is a **zero-length / collapsed edge** and is removed. Every *other*
edge that touched `v_src` (`{b, v_src}`, `{c, v_src}`, …) is rewritten to touch
`v_tar` instead: if an edge `{b, v_tar}` already existed it is *reused* (the two
would-be-duplicate edges merge into one), otherwise a fresh `{b, v_tar}` edge is
created carrying the old edge's attributes. Faces that had `v_src` as a corner
are rebuilt with `v_tar` in its place; a face that ends up with fewer than three
*distinct* corners after the substitution is dropped.

The net delta is *not* fixed by a simple formula the way dissolve-verts' is,
because it depends on how much of the welded vert's neighbourhood already
coincided with the target's. The deltas are best understood per-element-class
(§3–§5):

- every source vert is removed: **−(number of different map keys) V**;
- edges spanning a source and its own target collapse and are removed;
- edges spanning a source and a *third* vert are re-pointed, and merge away if
  the target already had that edge;
- faces are rebuilt, and any that degenerate below 3 corners are removed.

The one robust invariant is the **face-validity invariant** (the
degenerate-face + duplicate-face cleanup contract of the JVKE Euler operator,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5): no face with
fewer than three distinct corners ever survives the weld, and no two faces with
the same corner cycle ever both survive.

---

## 3. Phase A — mark sources and resolve positions

The operator runs in a fixed sequence of mesh-wide passes. The first pass
classifies verts and (optionally) moves targets.

### 3.1 Mark every source vert

Walk every vert of the mesh. A vert that is a **key** in `targetmap` is a
*source*: mark it with a transient delete-bit (see
[`../BMESH.md`](../BMESH.md) §7 for the tool-flag model). Sources are the verts
that will be removed in the final delete pass (§6). A vert that is not a key —
including verts that are only *targets*, and verts mentioned nowhere — is left
unmarked.

### 3.2 Merge header flags onto the target

As each source is marked, merge its header flags into its target's. The weld uses the
same merge for edges (§5.1) and for a face that doubles another (§5.3):

| Flag | On the element that stays |
|---|---|
| hidden | set only if both had it |
| sharp (edge) | set only if both had it |
| seam (edge) | set if either had it |
| smooth (face) | set if either had it |
| selected | set if either had it |
| selected in the UV editor (face) | set if either had it |
| tag | set if either had it |

So a visible vertex welded onto a hidden one leaves the target visible. The merge does not
depend on which of the two stays. With several sources on one target, merge them one at a
time: the target ends up hidden only if it and every source were.

BMesh stores sharp as a cleared smooth flag, which is why sharp is lost where smooth is
gained.

**Order along a chain.** Each pass merges flags as it comes to each element, in storage order,
and reads the flags as earlier merges left them. In a chain, storage order therefore decides
how far a flag travels. Take vertices with `a → v` and `v → b`, and only `a` selected:

| Stored first | Step 1 | Step 2 | `b` at the end |
|---|---|---|---|
| `a` | `a` into `v`: `v` is selected | `v` into `b` | selected |
| `v` | `v` into `b`: neither is selected | `a` into `v` | not selected |

Where `b` is stored makes no difference, and neither does the order of the pairs in the map.
Hidden follows the same steps: with `v` and `b` hidden and `a` visible, `b` ends visible if `a`
is stored first and hidden if `v` is.

Edges and faces follow the same rule in their own passes. With edges `{x, a}`, `{x, v}` and
`{x, b}` all present, `{x, b}` gets the flags of `{x, a}` only if `{x, a}` is stored before
`{x, v}`. With faces `[a, p, q]`, `[v, p, q]` and `[b, p, q]`, the first becomes a double of
the second and the second of the third, and the third gets the first one's flags only if the
first is stored before the second.

### 3.3 Cluster for centroid (only if `use_centroid`)

Group the sources by the target they map to. After all sources are marked,
compute for each target the average of its own position and every source position
in its cluster. When all averages are known, move each target to its own. This is
the *only* geometric effect weld-verts has, and it happens **before** any
topology surgery so that the later passes see the final positions. When
`use_centroid` is clear, the target keeps its original position and the sources'
positions are simply discarded with the sources.

A vertex mapped to itself is not in any group. It is still moved if other sources map to it.

**Chained targets.** In a chain, a source of one group is the target of another. Compute every
average from the positions before the weld, and only then write any of them. With `a → v` and
`v → b`, at `x = 0`, `4` and `8`, `v` moves to `(4 + 0) / 2 = 2` and `b` to
`(8 + 4) / 2 = 6`. No group then reads what another wrote, so the order of the groups and of
the pairs has no effect. The order in which the vertices are stored changes only the rounding
of the sums.

BMesh does not do this, and its result for `b` is not fixed. It handles the groups one at a
time: it reads the target and its sources, averages them and writes the target. The result
depends on whether a source has been written yet:

| First group | Second group | `b` ends at |
|---|---|---|
| `b`: `(8 + 4) / 2 = 6` | `v`: `(4 + 0) / 2 = 2` | 6 |
| `v`: `(4 + 0) / 2 = 2` | `b`: `(8 + 2) / 2 = 5` | 5 |

It takes the groups in the order of a hash table keyed by the address of the target. The same
mesh and map, built again at another address, gave both results, for every storage order of
`a`, `v` and `b` and both orders of the pairs. A caller cannot control it, so there is no single
BMesh result to match.

The average of the positions before the weld is always one of BMesh's possible results. A vertex
that stays is not a source, so no other group reads it. If BMesh takes the groups of all such
vertices first, each of them reads only positions that nothing has written yet.

BMesh's order of the groups matters only for a vertex that stays and has a source that is the
target of another vertex. In a map without chains, no group reads what another writes.

Note that source **vertex customdata is not interpolated onto the target.** The
target keeps its own per-vert attributes; the source's per-vert customdata is
freed with the source. (Per-loop and per-face customdata flow differently — see
§5.4. The centroid affects *position only*, never the customdata blend.)

---

## 4. Phase B — split faces whose own corners are being merged together

Before edges and faces are rewritten, one subtle case must be handled: a single
face two of whose corners are about to become the *same* vertex, where those two
corners are **not already adjacent** on the face. Welding them directly would
pinch the face into a figure-eight (the face would visit the merged vert twice
with material on both sides), which is not a valid face.

The fix is to **split such a face along the chord between the two corners
first**, so the merge happens on two separate, well-formed faces instead of one
self-touching one.

### 4.1 Detecting the pinch

For each face, walk its loop cycle from its first corner. For a corner `l` whose
vert is a source, look up its target `v_tar`, and find the first loop `l_tar` at
`v_tar` on the same face, counting from the face's first corner. If there is one,
and it is **neither `l` itself nor an immediate neighbour of `l`** on the face, then
welding `l`'s vert onto `v_tar` would make the face touch `v_tar` twice across a
non-trivial span. That is the pinch.

If the test fails at `l`, go on to the next corner. The next pinch can be at another
visit to the same source, or at another source. Only the first visit to the target is
tested, so a corner beside it is passed over even if a later visit to the target is
further away. Two sources that share a target are not a pinch unless the target itself
is on the face.

A vertex mapped to itself needs its own test. At a second visit to `v`, the target `v` has
its first visit elsewhere on the face, so the rule above asks for a split with `v` at both
ends. Pass that corner over and go on to the next one (§7).

| Face | Map | Split |
|---|---|---|
| `[0, 1, 2, 3, 1, 4, 5]` | 1 → 0 | The first 1 is beside 0. The second 1 to 0. |
| `[0, 1, 2, 0, 3, 4, 5, 6]` | 1 → 0, 4 → 0 | 1 is beside the first 0, and the second 0 is not tried. 4 to the first 0. |
| `[0, 1, 2, 3, 1, 4, 7, 0, 5, 6]` | 1 → 0 | The second 1 to the first 0, not to the second. |

The adjacency exclusion matters: if `l_tar` is immediately next to `l` around
the face, the merge just shortens one edge to nothing (handled cleanly by the
edge/face passes below), so no pre-split is needed. Only a *non-adjacent*
self-merge needs the chord.

### 4.2 The split

When a pinch is found, split the face along the chord from `l` to `l_tar` using
the face-split primitive (SFME,
[`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). Pass these two
loops, not their vertices. The face keeps the corners from `l` up to `l_tar`, and
the new face gets the rest. The chord is always a new edge, even if an edge already
joins the two vertices. This divides
the face into two sub-faces, one on each side of the chord. The merge of `l`'s
vert onto `v_tar` now happens along the new chord's shared corner rather than
across the interior of one face.

A single face may need **several** such splits (it may have multiple
independent corner-pairs being merged together). After cutting one chord, repeat
§4.1 on the original face, now shorter, and finish it before repeating it on the new
face. Each walk starts at that face's own first corner
([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3, "First loops"),
and stops when no corner passes the test. The order decides where the new faces are
stored. On `[0, 1, 2, 3, 1, 4, 5, 1, 6, 7]` with 1 → 0, the first chord leaves
`[7, 0, 1, 4, 5, 1, 6]` and `[0, 1, 2, 3, 1]`, each written from its first corner, and
the second splits the former. If no face slot is free before the weld, it ends with
`[7, 0, 6]`, `[0, 2, 3]` and `[0, 4, 5]`, in storage order. Each new face keeps the slot
that its split gives it (§6.1).

A face can still visit its target twice after this, because a corner beside the first
visit is passed over. What happens to it depends on the ring that the rebuild makes, with
collapsed sides left out. The face is dropped if that ring still repeats a vertex (§5.3) or
has fewer than three corners (§5.2). Otherwise it is rebuilt. With 1 → 0,
`[0, 1, 0, 3, 4]` is not split, both sides at 1 collapse, and `[0, 3, 4]` is left.

Each cut is one SFME call; the chord edges it creates are ordinary interior edges
that the later edge pass will treat like any other.

```
   The target T is corner 3. The map is 0 -> T. Corners 0 and 3 are
   not adjacent, and 0 is still a vertex of its own during the split:

        3=T --------- 2                3=T --------- 2
        /             |                / \           |
       /              |     split     /   \ chord    |
      4               |    ------->  4     \         |
        \             |                \    |        |
          \           |                  \  |        |
            \         |                    \|        |
             0 ------ 1                     0 ------ 1

   The chord 3-0 cuts the pentagon into a triangle (3,4,0) and a
   quad (0,1,2,3). After the weld of 0 onto T:

        T ---------- 2
       / \           |      T-4     a wire
      /    \         |      T-1-2   a face
     4       \       |
               \     |
                 \   |
                   \ |
                     1

     - the chord 3-0 collapses;
     - the triangle (3,4,0) becomes (T,4,T). It has only 2 distinct
       corners, so the face pass (§5.2) drops it;
     - the quad (0,1,2,3) becomes (T,1,2,T). The collapsed chord drops
       out, and the face is rebuilt as the triangle (T,1,2);
     - the edge 0-1 becomes T-1, which is made in the edge pass (§5.1);
     - the edge 4-0 would become 4-T, which is there already as the
       side 3-4. It is reused, and 4-0 is deleted. The only face on
       4-T was the dropped triangle, so 4-T stays as a wire.
   Without the pre-split the single pentagon would have tried to visit T
   twice across corners 0 and 3 — an invalid self-touching face — and
   §5.3's self-touch bail would have dropped the whole pentagon instead,
   leaving no surviving sub-face. The surviving triangle is therefore the
   observable that distinguishes "the §4 pre-split ran" from "it did
   not": a polygon of five or more sides with a non-adjacent self-merge
   keeps a sub-face only when the chord was cut first.
```

---

## 5. Phase C — rewrite edges and faces

With positions resolved (§3) and self-pinching faces pre-split (§4), the
operator rewrites the connectivity. This is two mesh-wide passes: edges first,
then faces.

### 5.1 The edge pass

Walk every edge `e = {v1, v2}`. Substitute each endpoint that is a source with
its target: `v1' = target_of(v1)` if `v1` is a source else `v1`, likewise `v2'`.
Three outcomes:

- **Neither endpoint is a source.** The edge is untouched.
- **Both substituted endpoints are the same vert** (`v1' == v2'`). The edge has
  collapsed to zero length — it now spans a single vertex. Mark it with a
  transient **collapse-bit** and mark it for deletion. It contributes nothing to
  the rewritten faces.
- **The substituted endpoints differ** (`v1' != v2'`). The edge must become
  `{v1', v2'}`. If an edge between `v1'` and `v2'` **already exists**, reuse it
  (the existing edge is the survivor); otherwise **create** a fresh `{v1', v2'}`
  edge with the old edge's customdata and every header flag but selection.
  Either way the *old* edge `{v1, v2}` is marked for deletion — its role is taken
  over by the survivor edge. Then, in both cases, merge the old edge's header
  flags into the survivor's (§3.2).

So after this pass, for every edge that touched a source there is a
corresponding survivor edge between the substituted endpoints (unless it
collapsed), and the old edge is flagged to die.

#### 5.1.1 Edges that the pass makes

The pass is a walk over the live edge pool in storage order
([`../BMESH.md`](../BMESH.md) §3, *Elements made during a walk*). An edge made during the
walk is visited if its slot is still ahead of the walk, and then handled like any other. This
matters only in a chained map, where the edge made can have a source at its end. In any other
map the new ends are targets that are not sources, and a visit changes nothing.

The steps:

1. Start at slot 0.
2. If the slot holds the last edge that the pool has room for, note that the walk ends after
   it. Do this before handling the edge.
3. If the slot is free, go on. If it holds an edge, apply §5.1. An edge made now takes the
   slot freed last. If none is free it takes the first slot never used, in a new chunk if
   need be.
4. End if step 2 said so or no edge is stored further on. Otherwise go to the next slot, and
   to step 2.

An implementation without chunks computes the room for step 2, the number of slots in all chunks,
as the largest of three numbers:

- `used` rounded up to a multiple of 1638. `used` is one more than the highest edge slot ever used,
  counting slots that are free now. Take it as it is when the walk comes to the slot, with the
  edges made so far.
- 1638 times the number of chunks that the edge pool started with. That number depends on the count
  of edges that the mesh was made with ([`../BMESH.md`](../BMESH.md) §3, *Starting chunks*).
- 1638.

Step 2 therefore applies only when the slot is 1637, 3275 and so on, no later slot has ever been
used, and the pool did not start with a further chunk. When the last edge of a mesh is deleted, or
the whole mesh is cleared, the pool is back to one chunk. Count `used` from 0 again, and take the
number of starting chunks as one. This is for the room only: which slots are used next is a
separate rule ([`../BMESH.md`](../BMESH.md) §3).

A new edge that has a source at its end has one of two fates:

- **Visited.** §5.1 is applied to it again: it collapses, or an edge one step further along
  the chain takes its place. Either way it is marked for deletion. This repeats while each new
  edge lands ahead of the walk.
- **Not visited.** It keeps its source and gets no mark. It is not replaced, so the edge at
  the end of the chain is there only if the mesh had it or another edge leads to it. The
  sweep deletes the unvisited edge with the source, in the vertex pass (§6.1).

Two edges can have been made in one order and be stored in the other. They are visited in
storage order, which decides the slots of the edges made for them and which flags are merged
first (§3.2).

**Example: an edge that is not visited.** The mesh has vertices `x`, `a`, `v`, `b`, `p`, `q`
and `r`, and no faces. Edge `{p, q}` has been deleted, so slot 0 is free. The map is `a → v`,
`v → b`.

| Slot | Before | After slot 1 is handled | After the weld |
|---|---|---|---|
| 0 | free | `{x, v}`, new | free |
| 1 | `{x, a}` | `{x, a}`, marked | free |
| 2 | `{p, r}` | `{p, r}` | `{p, r}` |

1. Slot 0 is free. The walk goes on.
2. Slot 1 holds `{x, a}`. It becomes `{x, v}`, which is made in slot 0. `{x, a}` is marked.
3. Slot 2 holds `{p, r}`, which has no source. The walk ends.
4. The sweep deletes `{x, a}` in its edge pass, and `{x, v}` when it deletes `v`.

`x` stays and has no edge. The next edges made take slot 0, then slot 1.

**The same edges with the free slot at the end.** Now `{x, a}` is in slot 0, `{p, r}` in slot
1, and slot 2 is free. `{x, v}` is made in slot 2, ahead of the walk. When the walk gets
there, it makes `{x, b}` in slot 3 and marks `{x, v}`. The weld leaves `{p, r}` and `{x, b}`.

Now put `{x, a}` in slot 1 and `{p, r}` in slot 3, with slots 0 and 2 free and slot 2 freed
last. `{x, v}` is made and visited in slot 2, and `{x, b}` is then made in slot 0, behind
the walk. `{x, b}` stays all the same: it has no source, so it needs no visit.

**A full pool.** Suppose no slot is free, `{x, a}` is in the last slot of the last chunk, and
no earlier edge has made a new one. `{x, v}` starts a new chunk, but the walk has already found
that there is none (step 2). `{x, v}` is not visited and goes with `v`. If an edge handled
earlier in the walk had started the chunk, the walk would go on into it and visit `{x, v}`.

**The same edges in a mesh made with room.** Edges fill slots 0 to 1637. `{x, a}` is in slot 1637,
and no other edge has a source at its end. `{x, v}` is made in slot 1638 in each case:

| Mesh | Chunks before the weld | Walk after slot 1637 | At `x` after the weld |
|---|---|---|---|
| made empty, or with room for at most 1024 edges | 1 | ends | no edge |
| made with room for 1025 edges | 2 | visits `{x, v}` and makes `{x, b}` in slot 1639 | `{x, b}` |

If the edges fill slots 0 to 3275 instead, with `{x, a}` in slot 3275, the walk ends there with
room for at most 2047 edges. It goes on with room for 2048, which is 3 chunks.

A list of the edges taken before the pass, with each new edge added at its end, is not
equivalent. It visits every new edge, and in the order they were made.

### 5.2 The face pass

Walk every face `f`. First scan its corners: does any corner's vert map (is a
source)? Does any of its edges carry the collapse-bit from §5.1? If no corner is
a source, the face is untouched. Otherwise the face must be **rebuilt** around
the substituted verts, dropping the collapsed edges:

1. Mark the original face for deletion. A rebuild in §5.3 takes the mark off again.
2. Compute the face's *substituted corner count*: `f.len` minus the number of
   collapse-bit edges on it. If this is **below 3**, the face has degenerated to
   a sliver (a 2-gon or 1-gon) and **is not rebuilt** — it is simply dropped
   (its delete mark stands, and it gets no new corners). This is how a
   triangle two of whose corners merge together, or a quad three of whose
   corners merge, vanishes entirely.
3. If the count is 3 or more, build the **replacement corner list** by walking
   the original face's loop cycle and, for each loop, taking the substituted
   vert and the survivor edge that leads to the *next* substituted vert
   (§5.1), skipping any step where the two consecutive substituted verts are
   equal (a collapsed edge contributes no corner). The result is an ordered
   ring of distinct verts and the survivor edges between them.

   The ring rebuild reads each corner's map value exactly once. So under a chained map `{a →
   b, b → c}`, a corner on source `a` becomes `b` (its *direct* value), **not** `c`, even
   though `b` is itself a source that will be deleted in §6. The ring therefore can still
   contain a delete-marked intermediate vert.

   A side with neither end mapped keeps the edge it is on. If a second edge joins the
   same two vertices, a lookup could return that one and move the face onto it.

   For a side with a mapped end, look up the edge between the two substituted vertices in
   the live mesh. Pass the vertex of the side's own corner first and that of the next
   corner second. When several edges join the two vertices, the order can decide which one
   comes back ([`../BMESH_API.md`](../BMESH_API.md) §6). Two faces that run along the same
   pair of vertices in opposite directions can then land on different edges.

   Because §5.1 deferred all deletions, the collapsed/intermediate edges are still present
   at rebuild time, so the rebuild will happily pick up a **delete-marked** edge (e.g. the
   original `{a, b}` edge, or an intermediate `{x, b}` that §5.1 has replaced by `{x, c}`)
   to span a ring step. It can also pick up an `{x, b}` that the edge pass did not visit
   (§5.1.1). That edge has no mark, but goes with `b`. The rebuilt face is only provisional:
   if any edge or vert it leans on is delete-marked, §6's cascading sweep reaps the rebuilt
   face along with that element. A face rebuilt on an intermediate vertex therefore goes,
   while an edge carried to the end of the chain stays (§7).

### 5.3 Rebuilding the face

From the rebuilt corner ring:

- **If a face with that corner ring already exists**, in either winding, the old face is
  its double. The ring is discarded, the old face keeps its delete mark, and its flags are
  merged into the existing face's (§3.2). If the existing face was itself rebuilt earlier in
  this pass, it has already lost its selection (table below), so it ends up selected only if
  the old face is. This is the duplicate-face contract
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.5). If the old face was
  the mesh's active face, the existing face becomes active
  ([`../BMESH_API.md`](../BMESH_API.md) §9).

  The lookup covers every face still in the mesh, whether or not it is marked for
  deletion. That includes the face being rebuilt. A face whose ring comes out as its own,
  because a vertex is mapped to itself or the map permutes the corners, is its own double:
  it keeps the mark and goes in the sweep's face pass (§6.1).
- **If the corner ring would re-use a vert twice** (the rebuild walk lands on a
  vert already placed in the ring — a self-touch the §4 pre-split was meant to
  prevent but that a pathological many-to-one map can still reach), the rebuild
  **bails**: no face is created and the old face just dies. This is the
  conservative guard against emitting an invalid self-touching face.
- **Otherwise** the face itself takes the new ring and loses its delete mark. It keeps its
  handle, its storage slot, its per-face customdata and its material slot. Its first corner is the first one in
  the ring, so it comes from the first corner of the old cycle that contributes one. Each
  new corner copies the per-loop customdata of the old corner it comes from.

  Attach the new corners to their edges, in ring order, before detaching the old ones, and
  detach the old ones before going on to the next face. A new corner goes in after the
  edge's radial entry and becomes the entry
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §6.5). If the old corner is
  the entry and is detached first, the new one goes in one place further round.

  One way to do this is to build the ring as a temporary face, exchange the corner cycles
  of the two faces, and delete the temporary face with the old corners. Triangulation can
  use the same exchange to keep its source face
  ([`../BMESH_POLYGON_TRIANGULATION.md`](../BMESH_POLYGON_TRIANGULATION.md) §9.5).
  Creating a new face and deleting the original in §6 gives the same topology but not the
  same result: the face moves to another slot, later walks over the faces meet it at another
  time, and a caller's handle to it is dead.

  The rebuilt face's other state:

  | State | After the rebuild |
  |---|---|
  | smooth, hidden, tag | as before |
  | selected, and selected in the UV editor | cleared |
  | UV vertex and UV edge selection of its corners | cleared, although the corners copy their per-loop customdata |
  | stored normal | as before, not computed from the new ring |
  | tool flags, of this operator and of every operator it runs inside | cleared |

  The outermost operator recomputes every normal when it returns
  ([`../BMESH.md`](../BMESH.md) §11.3) and flushes the selection (§6 there). In vertex or
  edge mode the flush can select the face again. In face mode the face stays deselected.

#### 5.3.1 Marks of the calling operator

An operator that runs a weld may have marked elements with tool flags
([`../BMESH.md`](../BMESH.md) §7), and may collect its output from the marks afterwards.
The weld leaves the caller's marks like this:

| Element | Caller's mark after the weld |
|---|---|
| a vertex that stays, targets included | unchanged |
| an edge that stays, including one that replaced edges are merged into | unchanged |
| an edge made in §5.1 | none, even if the edge it replaces had one |
| a face that is not rebuilt, including one that others became doubles of | unchanged |
| a rebuilt face | none |
| a new half of a split (§4.2) | none |

No mark moves from a deleted element to the one that takes its place. So a list built from
marks set before the weld leaves out every face that had a source among its corners, and
every edge that had one as an end. The rebuilt faces are still in the mesh, under the same
handles. An implementation that keeps a list of handles, and drops the dead ones after the
weld, would wrongly keep them.
[`MIRROR.md`](MIRROR.md) §1 and [`SYMMETRIZE.md`](SYMMETRIZE.md) §1 collect `geom.out` this
way. [`DISSOLVE_DEGENERATE.md`](DISSOLVE_DEGENERATE.md) §6 reads its input marks after a
weld.

### 5.4 Customdata on survivors

- **Per-vert:** the surviving target keeps its own vertex customdata; sources'
  vertex customdata is discarded (§3). Centroid affects position only.
- **Per-edge:** a *created* survivor edge is seeded from the old edge it
  replaces (the first old edge that maps to that survivor); a *reused* survivor
  edge keeps its own customdata. The header flags of every old edge that folds
  onto it are merged into its own (§3.2). That includes the edge a created one
  replaces: creation copies every flag but selection, and the merge adds the
  selection. So if no other edge folds onto it, a created edge ends with exactly
  the old edge's flags.
- **Per-face:** a rebuilt face keeps its own per-face customdata.
- **Per-loop:** each surviving corner of a rebuilt face copies its per-loop
  customdata from the original loop at the same corner. Corners that vanished
  (collapsed edges) contribute nothing.

The canonical-form comparison ([`../MESH_COMPARISON.md`](../MESH_COMPARISON.md))
treats per-element customdata as an observable axis only when the test captures
those layers; the *topology* outcome (which verts/edges/faces survive and their
incidence) is the primary contract and is always observable.

---

## 6. Phase D — delete the marked geometry

After the edge and face passes have flagged every collapsed edge, every old
rewritten edge, every source vert, and every face that was dropped or became a
double, a single **delete-tagged** sweep
([`DELETE.md`](DELETE.md) §8, the *tagged-only* context) removes everything
carrying the delete-bit. The sweep does not expand the tagged set — it never
cascades *downward* to drag in sub-elements a survivor still needs — but each
individual removal is a kernel element-kill that cascades **upward** through the
incidence it bounds ([`DELETE.md`](DELETE.md) §3): killing a tagged vert first
kills every edge still incident on it, and killing an edge first kills every
face still incident on it. So the *reach* of the sweep is the upward closure of
"incident on a tagged vert/edge," not merely the set of tagged elements
themselves.

For well-formed input this distinction is invisible, because nothing a survivor
references is ever tagged: a survivor edge or face is built (§5.1, §5.3) only
out of *substituted* verts, and in well-formed input every substituted vert is a
map **value** — a target, never a key, hence never delete-marked. The cascade
therefore touches only the doomed old elements and stops at the survivors. The
cascade *does* bite in exactly one situation: a chained map (§7), where a map
value is itself a key and so stays delete-marked through the whole run.

In a chained map, faces and edges fare differently:

- **A face rebuilt on an intermediate vertex goes.** The rebuild substitutes once (§5.2), so
  the ring can still name a source. The face is deleted with a marked edge that it is on or,
  if none is marked, with the vertex.
- **An edge carried to the end of the chain stays.** Its ends are not sources. The edges it
  went through on the way, `{x, b}` in `{a → b, b → c}`, are marked and go in the edge pass.
- **An edge that the walk did not come back to goes with its source.** It has no mark, so the
  edge pass of the sweep leaves it. Deleting the source deletes it, together with any face
  on it (§5.1.1).

The survivor edges and faces created/adopted in §5 are not *directly* tagged and
survive **unless** the cascade reaches them through a still-tagged vert or a
still-tagged edge, as just described.

This is why the operator marks-then-sweeps rather than deleting inline: the
edge and face passes need to read the *original* (pre-deletion) topology to
build the substituted rings, so deletion is deferred to the very end, the same
deferral discipline dissolve-verts uses (§6 there) and connect-verts uses for
duplicate faces ([`CONNECT_VERTS.md`](CONNECT_VERTS.md) §6.3).

### 6.1 Storage slots

These rules use the slot order of [`../BMESH.md`](../BMESH.md) §3, *Storage order*: a new
element takes the slot freed last, or the first slot never used when none is free. If the sweep
frees the last element of a kind whose pool has more than one chunk, the pool is reset, and the
next elements of that kind take its slots from the first up.

**Survivors.** No element that survives changes its slot.

| Element | Slot after the weld |
|---|---|
| a face with no source, or one that others became doubles of | its own |
| a rebuilt face | its own, however many faces are rebuilt |
| the half of a split that keeps the face (§4.2) | the face's |
| the new half of a split | the one it took at the split |
| an edge made in §5.1 | the one it took when it was made. This also decides whether the walk visits it (§5.1.1) |

New halves and new edges are made before the weld frees any slot. They use up slots that
were free before it, newest first, and then go to the end.

**Rebuilds.** A rebuild leaves the free face slots as they were. An implementation that uses
a temporary face must free its slot before going on to the next face.

**The sweep.** It takes the faces first, then the edges, then the vertices. Each pass goes
through its kind in storage order and deletes the marked elements:

1. Faces that were dropped or became doubles, of themselves too (§5.3).
2. Collapsed and replaced edges. Deleting an edge first deletes the faces still on it, in
   radial order from the entry. Only a map with a key among its values leaves any (§7).
3. Sources. Deleting a vertex first deletes the edges still on it, in disk order from the
   anchor, again only with such a map. These are the edges that §5.1.1 left unvisited. Any
   face on one goes just before it.

Unless its pool was reset, the slot freed last is the first one used again. Without such a
map, the next face made after the weld therefore takes the slot of the last face in storage
order that was dropped or became a double, and the ones after it the slots of the earlier
such faces, going backwards. Then come the slots that were free before the weld and that no
split has taken. Edges and vertices follow the same pattern.

For example, take a square of 2 × 2 cells over vertices 0 to 8, in rows of three, with each
cell cut into two triangles. No slot is free. Weld 4 onto 3:

| Slot | Before | After the weld | After four more faces |
|---|---|---|---|
| 0 | `[0, 1, 4]` | `[0, 1, 3]` | |
| 1 | `[0, 4, 3]` | free | second new face |
| 2 | `[1, 2, 5]` | `[1, 2, 5]` | |
| 3 | `[1, 5, 4]` | `[1, 5, 3]` | |
| 4 | `[3, 4, 7]` | free | first new face |
| 5 | `[3, 7, 6]` | `[3, 7, 6]` | |
| 6 | `[4, 5, 8]` | `[3, 5, 8]` | |
| 7 | `[4, 8, 7]` | `[3, 8, 7]` | |
| 8 | | | third new face |
| 9 | | | fourth new face |

For a chained map, take a 3 × 3 grid of quads over vertices 0 to 15, in rows of four. Each
face starts at its lowest corner and goes on to the vertex after it. No slot is free. The
faces were added in slot order, and each one made its missing edges in this order: first
the closing edge, from its last corner to its first, then the others from the first corner
on. Under `{5 → 6, 6 → 7}`, faces 0, 1, 3 and 4 are rebuilt on vertex 6, and the edge pass
of the sweep deletes them in the order 4, 1, 0, 3. The next four faces take slots 3, 0, 1
and 4. Another edge order can give another face order.

---

## 7. Edge cases

Cases worth calling out because they are easy to get wrong:

- **Empty map.** No vert is a key, so nothing is marked, no pass does anything,
  nothing is deleted. The mesh is unchanged.

- **A target is also a source (chained map `a → b`, `b → c`).** The operator
  does not follow chains through the map. Each lookup replaces a key by its direct value.
  The edge pass can visit an edge that it made and replace it again, so an edge can reach
  the end of the chain, or be lost if its slot is behind the walk (§5.1.1). The face rebuild
  substitutes once per corner (§5.2), so a face that had a corner at `a` goes with `b`.
  Topology, slots and flags are fixed by the map and by how the mesh is stored, free slots
  and the room in the edge pool included (§5.1.1). The order of the pairs in the map has no
  effect, unless a key has several values (§1.1). With `use_centroid`, the position of `c` is
  not fixed in BMesh, and §3.3 says which one to use. Callers that want `a` and `b` both at `c`
  must map both to `c`. Find-doubles does so unless its input lists a vert twice
  ([`FIND_DOUBLES.md`](FIND_DOUBLES.md) §6.1).

  Concretely, take the `pentagon` (corner ring `0-1-2-3-4`, ring edges
  `{0,1},{1,2},{2,3},{3,4},{4,0}`) under the chained map **`{0 → 1, 1 → 2}`** —
  vert `1` is both the value of `0`'s entry and the key of its own entry.
  No edge slot is free. The passes do this:

  - **§3** delete-marks `0` and `1`; `2,3,4` are untouched.
  - **§4** finds no pinch: `0`'s target `1` and `1`'s target `2` are each
    *adjacent* on the ring, so no chord is cut.
  - **§5.1** walks the live edge set:
    - `{0,1}`: both endpoints substitute (`0→1`, `1→2`) to differing verts
      `{1,2}` → reuse the existing `{1,2}` edge; `{0,1}` marked delete.
    - `{1,2}`: substitutes to `{2,2}` → collapse-marked and delete-marked.
    - `{2,3}`, `{3,4}`: neither endpoint a source → untouched.
    - `{4,0}`: `0` substitutes to `1`, giving `{4,1}` (differs) → **create
      `{4,1}`**; original `{4,0}` marked delete.
    - `{4,1}` took a new slot at the end, so the walk comes to it (§5.1.1). Endpoint
      `1` *is* a source (`1 → 2`), so the rule fires again: `{4,1}` differs from
      `{4,2}` → **create `{4,2}`**; the intermediate `{4,1}` is marked delete.
    - The walk comes to `{4,2}`: neither `4` nor `2` is a source → untouched,
      so `{4,2}` is a **terminal survivor**.
  - **§5.2** rebuilds the pentagon face: substituted corner count `5 − 1 = 4 ≥ 3`,
    so it rebuilds. Direct-once substitution gives the ring `(1,2,3,4)` (the
    collapsed `1→2` step contributes no corner). To span the ring step from
    corner `4` back to corner `1`, the rebuild's edge-existence query returns the
    still-alive (but delete-marked) intermediate `{4,1}` — *not* the terminal
    `{4,2}`, because the ring vert is `1`, not `2`. To span `1→2` it picks up the
    still-alive (collapse/delete-marked) `{1,2}` edge.
  - **§5.3** finds no duplicate and no repeated vert, so the face **becomes the
    4-gon `(1,2,3,4)`** spanning `{1,2}`, `{2,3}`, `{3,4}`, `{4,1}`. Note the
    ring still contains vert `1` (still delete-marked) and leans on edges `{1,2}`
    and `{4,1}` (both delete-marked) — nothing in §5.2/§5.3 strips those marks.
  - **§6**'s cascading sweep runs faces → edges → verts:
    - Tagged **edges** `{0,1}`, `{1,2}`, `{4,0}`, `{4,1}` are killed. Killing
      `{1,2}` (and `{4,1}`) cascades upward to the rebuilt 4-gon — which used
      them as boundary edges — **reaping the 4-gon**. **Final surviving face
      count F = 0.**
    - Tagged **verts** `0` and `1` are killed. By now no *surviving* edge is
      incident on either: the terminal `{4,2}` is on verts `4` and `2`, so the
      vert-kill cascade reaches nothing new.

  **Surviving edges: `{2,3}`, `{3,4}`, and `{4,2}` — three edges, including the
  chain-flattened `{4,2}`.** The three surviving verts are `{2,3,4}`. With a free slot before
  `{4,0}`, `{4,1}` could be made there. The walk would then not come to it, `{4,2}` would not be
  made, and only `{2,3}` and `{3,4}` would be left.

  The *flattened* intent — merge `0` onto `1` and keep `1` as the survivor — is
  the single-entry map **`{0 → 1}`** (vert `1` is now a value only, never a key).
  Now the edge pass re-points `{0,1}` and `{4,0}` onto `1` and makes
  `{4,1}`, which has no source and stays, visited or not. The face rebuild produces
  the same `(1,2,3,4)` ring, but vert `1` and edge `{4,1}` are now **not**
  delete-marked, so §6 kills only vert `0` and its doomed old edges; the 4-gon
  **survives** (**F = 1**) and the surviving edges are the full ring
  `{1,2},{2,3},{3,4},{4,1}`. The sole difference between the two readings is
  whether the rebuilt ring's verts/edges are still delete-marked when §6 runs;
  the surviving-face count (1 vs 0) is the observable that discriminates them,
  and the surviving-edge sets differ in kind (a closed ring on `1` vs the open
  set `{2,3},{3,4},{4,2}` whose `{4,2}` betrays the chain-flatten).

- **A vertex mapped to itself (`v → v`).** `v` is a key, so §3.1 marks it for
  deletion, and being its own target does not save it. Every edge and face at
  `v` after the rewrite goes with it in §6, including those moved there from
  another source. Their other vertices stay, unless they are keys too. An entry
  like this is not the same as leaving `v` out of the map.

  The edge pass marks the edges at `v` as it does those at any source, although their ends
  do not change: looking up `{v, x}` returns that edge, or one parallel to it. The sweep
  therefore deletes them in its edge pass, in storage order. If they were left for the
  vertex pass, they would go in the disk order of each vertex, and new edges would take
  the slots in another order (§6.1). A face with no other source is its own double (§5.3).

  A face that visits `v` twice, on corners that are not neighbours, must not be split
  between them. BMesh does split it, which makes an edge from `v` to itself
  ([`../RADIAL_EDGE_STRUCTURE.md`](../RADIAL_EDGE_STRUCTURE.md) §8.3). It then usually
  does not return: with only 0 → 0, it hangs on `[0, 1, 2, 0, 3, 4]` alone or beside
  other faces. Where it did finish, the self-made edge and every face at `v` were gone,
  as this section says. Passing the corner over (§4.1) gives that result every time.

  Bridge-loops builds
  one when its two loops share a vertex that falls on the same rung
  ([`BRIDGE_LOOPS.md`](BRIDGE_LOOPS.md) §8.2). Pointmerge and the spatial mode of
  remove-doubles do so if their input lists a survivor twice
  ([`POINTMERGE.md`](POINTMERGE.md) §5, [`REMOVE_DOUBLES.md`](REMOVE_DOUBLES.md) §5).

- **Both endpoints of an edge welded together** (`{v1, v2}` with `v1 → v2`, or
  both `v1 → t` and `v2 → t`). The edge collapses to zero length: §5.1 marks it
  collapse-and-delete, it contributes no corner to any rebuilt face, and it is
  removed in §6. Any face that used that edge loses one corner; if that drops
  the face below 3 corners it is reaped (§5.2). This is exactly the **edge
  collapse** primitive expressed as a one-entry weld, which is why the
  high-level collapse operator delegates here.

- **A triangle two of whose corners merge.** Substituted corner count is `3 − 1
  = 2`, below the minimum, so the triangle is dropped entirely (§5.2). Its third
  edge survives only if some *other* face or the edge pass keeps it; otherwise
  the triangle vanishes leaving a single edge or nothing, mirroring
  dissolve-verts' triangle-corner reaping
  ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md) §6.6).

- **Many sources onto one target (pointmerge-style).** All sources in the
  cluster map to the same survivor; with `use_centroid` the survivor moves to
  the cluster centroid, otherwise it stays put. Every face spanning several of
  the merged verts collapses its inter-source edges and rebuilds; faces entirely
  inside the cluster (all corners merge to the one survivor) degenerate and
  drop.

- **Non-adjacent self-merge inside one face.** Handled by the §4 pre-split: the
  face is chorded before the weld so it never becomes self-touching. A
  *pathological* map that still drives a rebuilt ring to re-use a vert is caught
  by the §5.3 bail guard.

- **Duplicate face after weld.** Two faces whose rebuilt corner rings coincide
  (e.g. welding the two quads of a shared-edge pair so they both become the same
  triangle) → §5.3 keeps the pre-existing one and drops the rebuilt duplicate,
  honouring the no-coincident-faces invariant.

- **Wire edge whose endpoint is welded.** A face-less wire edge `{a, v_src}`
  with `v_src → v_tar` is re-pointed to `{a, v_tar}` by the edge pass (§5.1) like
  any other edge — reused if `{a, v_tar}` already exists, else created — and the
  old wire edge is deleted. A wire edge *between* a source and its own target
  collapses and is removed.

- **Non-manifold fan / spine at a welded vert.** The edge and face passes
  operate per-element and make no manifold assumption: a radial-≥3 edge whose
  endpoint is welded is re-pointed once (its radial faces are each rebuilt
  independently in the face pass). Welding the apex of a non-manifold fan
  rewrites every incident face; any that degenerate drop, the rest keep the
  target as a corner. There is no special non-manifold rejection — weld-verts is
  defined purely by the substitute-rewrite-reap contract.

- **Source vert with no incident geometry (isolated).** Marked for deletion in
  §3, touched by no edge or face pass, removed in §6. The target is unaffected
  except for the header-flag merge (and the centroid shift if enabled).

- **`use_centroid` with a single source per target.** The centroid of a target
  and one source is their midpoint, so the survivor moves halfway. With
  `use_centroid` off, the survivor stays at its own position. This is the only
  parameter that changes vertex *positions*; it never changes which elements
  survive.

---

## 8. Implementation pseudocode

```rust
fn weld_verts(mesh: &mut Mesh, params: WeldVertsParams) {
    // v_src -> v_tar. Reads the entries in the order they were put in, and keeps
    // one value for each key (§1.1).
    let map = &one_value_per_key(&params.targetmap);

    // §3 — Phase A: mark sources, merge flags, resolve centroid positions.
    let mut clusters: Map<VertRef, Vec<VertRef>> = Map::new();
    for v in verts_of_mesh(mesh) {
        let Some(v_tar) = map.get(v) else { continue }; // not a source
        mark_delete(mesh, v);
        merge_header_flags_onto(mesh, v_tar, v); // §3.2
        if params.use_centroid && v_tar != v {
            clusters.entry(v_tar).push(v);
        }
    }
    if params.use_centroid {
        // All averages before any write: in a chained map, a source can be the
        // target of another group (§3.3).
        let mut moves = Vec::new();
        for (v_tar, sources) in &clusters {
            let mut sum = position(mesh, v_tar);
            for &s in sources { sum += position(mesh, s); }
            moves.push((v_tar, sum / (sources.len() + 1) as f32));
        }
        for (v_tar, centroid) in moves {
            set_position(mesh, v_tar, centroid);
        }
    }

    // §4 — Phase B: pre-split faces with a non-adjacent self-merge.
    for f in faces_of_mesh(mesh) {
        split_self_merging_face(mesh, f, map); // recursive over sub-faces
    }

    // §5.1 — Phase C edge pass.
    //
    // A walk over the slots of the live pool. It visits an edge made below only if
    // that edge's slot is still ahead (§5.1.1).
    let mut slot = 0;
    loop {
        // Before the edge is handled: a chunk added while handling it is too late.
        // `used` is one more than the highest edge slot ever used, free ones included.
        // `starting_chunks` is the number of chunks that the edge pool started with.
        // After the last edge is deleted or the mesh is cleared, count them as 0 and 1.
        let room = used(mesh.edges)
            .next_multiple_of(1638)
            .max(1638 * starting_chunks(mesh.edges))
            .max(1638); // §5.1.1
        let is_last = slot + 1 == room;
        if let Some(e) = mesh.edges.live_at(slot) {
            repoint_edge(mesh, map, e);
        }
        slot += 1;
        if is_last || slot >= one_past_last_live_slot(mesh.edges) {
            break;
        }
    }

    // §5.2/§5.3 — Phase C face pass.
    for f in faces_of_mesh(mesh) {
        let touches_source = corners_of(mesh, f).any(|l| map.contains(vert(l)));
        if !touches_source { continue; }
        mark_delete(mesh, f);
        let collapsed = count_collapse_edges(mesh, f);
        if face_len(mesh, f) - collapsed < 3 {
            continue; // degenerate — dropped, not rebuilt
        }
        // Skips collapsed sides. A side with neither end mapped keeps its own edge.
        // Any other takes edge_between(this corner's vertex, the next corner's).
        let ring = rebuild_substituted_ring(mesh, f, map);
        // Either winding, marked faces and `f` itself included.
        if let Some(existing) = face_exists(mesh, &ring.verts) {
            merge_header_flags_onto(mesh, existing, f);
            continue; // `f` keeps its mark, also when `existing` is `f`
        }
        if ring.has_repeated_vert() {
            continue; // §5.3 self-touch bail
        }
        // Same handle, slot, per-face customdata and stored normal. The new
        // corners go onto their edges before the old ones come off.
        give_new_corners(mesh, f, &ring);
        clear_selection(mesh, f);
        clear_tool_flags(mesh, f); // the caller's too (§5.3.1)
        unmark_delete(mesh, f);
    }

    // §6 — Phase D: one delete-tagged sweep, face -> edge -> vert order, each
    // kind in storage order (§6.1).
    delete_tagged(mesh);
}
```

```rust
// §5.1, for one edge.
fn repoint_edge(mesh: &mut Mesh, map: &TargetMap, e: EdgeRef) {
    let [v1, v2] = endpoints(mesh, e);
    if !map.contains(v1) && !map.contains(v2) {
        return; // neither end is a source; one mapped to itself is (§7)
    }
    let v1p = map.get(v1).unwrap_or(v1);
    let v2p = map.get(v2).unwrap_or(v2);
    mark_delete(mesh, e);
    if v1p == v2p {
        mark_collapse(mesh, e);
        return;
    }
    // A new edge takes the slot freed last, or one at the end. It copies all of
    // `e`'s flags but its selection, which the merge adds.
    let survivor = edge_between(mesh, v1p, v2p)
        .unwrap_or_else(|| create_edge(mesh, v1p, v2p, /*from*/ e));
    merge_header_flags_onto(mesh, survivor, e);
}
```

The Euler/primitive inventory:

- **Face-split (SFME)** — the §4 pre-split, one call per non-adjacent
  self-merge chord.
- **Edge create / edge lookup** — the §5.1 edge re-pointing.
- **Corner replacement / face lookup** — the §5.3 rebuild / duplicate adoption.
- **Delete-tagged** — the single §6 cleanup sweep.

Weld-verts adds no new Euler operator of its own; it is a *composition*. Its
contribution is the substitute-rewrite-reap discipline and the precise rules for
collapsed edges, degenerate faces, and duplicate faces.

---

## 9. Complexity

Let `V`, `E`, `F` be the mesh element counts and `C` the total face-corner
count. The operator is a fixed number of mesh-wide passes:

- Phase A (§3): O(`V`) to mark + the centroid cluster build, plus O(cluster
  sizes) = O(map size) for the averaging.
- Phase B (§4): O(`C`) to scan corners, plus one SFME per pre-split (rare —
  only non-adjacent self-merges).
- Phase C edge pass (§5.1): O(`E`), each edge doing one O(1) map lookup and one
  O(valence) edge-existence query for the re-point.
- Phase C face pass (§5.2/§5.3): O(`C`) to rebuild rings, plus one
  face-existence query per rebuilt face. The query goes through every face at the
  first vert of the rebuilt ring, so it costs O(faces at that vert).
- Phase D (§6): O(`V + E + F`) for the tagged sweep.

Total: **O(`V + E + C`)** if no vert has many edges or faces, with a small number of
SFME calls proportional to the number of self-merging faces. There is no region BFS.

If many rebuilt faces start at one vert, the face lookups grow with the square of its
face count. The south pole of a UV sphere is such a vert
([`CREATE_UVSPHERE.md`](CREATE_UVSPHERE.md) §3). With two bands, BMesh's merge takes 4
times as long for each doubling of the columns, from 30 ms at 2000 to 1.9 s at 16,000,
and nearly all of that is the lookup.

---

## 10. Equivalence and testing

Two weld-verts implementations are compatible if, for every `(targetmap,
use_centroid)` and input mesh:

- the post-operator meshes are isomorphic per
  [`../MESH_COMPARISON.md`](../MESH_COMPARISON.md);
- every surviving element is in the slot that §6.1 gives it;
- the free slots are used again in the order that §6.1 gives.

Three points qualify the comparison:

- **Customdata seeding** (§5.4). A created survivor edge takes its customdata
  from the old edge it replaces, and a rebuilt face keeps its own; pinning
  this requires per-edge / per-face / per-loop customdata on the source mesh and
  matching the §5.4 source rule. The *topology* outcome is customdata-independent
  and is the primary axis.

- **Centroid float tolerance.** With `use_centroid`, the survivor position is an
  average; two implementations agree within the position-quantisation epsilon of
  the canonical comparison.

- **Centroids in a chained map.** The position of a vertex that stays and has a target among
  its sources is not fixed in BMesh (§3.3). Compare it with the average of the positions before
  the weld instead, and leave out the normals of the faces on it.

The canonical comparison ignores storage. To test the slots, compare the faces in storage
order, then make a few vertices, edges and faces after the weld and compare where they go.

Strong A/B cases to cover (building on
`bmesh-compat-tests/src/fixtures.rs`):

- **Two-quad strip, weld one shared-edge endpoint onto the other.** The shared
  edge collapses; the two quads each lose a corner. The canonical "edge
  collapse via weld" case — pins §5.1 collapse + §5.2 corner-drop. Use
  `two_quads_shared_edge` welding vert 1 → vert 2 (or 2 → 1).

- **Single quad, weld two opposite corners together.** A `quad` with `0 → 2`
  (non-adjacent self-merge) chords along 0–2, which splits the quad into
  triangles `(0,1,2)` and `(0,2,3)`. Welding 0 onto 2 collapses the shared 0–2
  chord in **both** sub-triangles, so each drops to 2 distinct corners and is
  reaped by §5.2 — **the whole face disappears**, leaving only the re-pointed
  perimeter edges (`{1,2}`, `{2,3}` re-pointed, and the original `{0,1}`/`{0,3}`
  re-pointed onto vert 2). This case is *not* a clean pre-split regression pin:
  it reaches the same end state (face gone) whether or not §4 runs, because
  without the pre-split §5.3's self-touch bail also drops the face. Use the
  pentagon case below to pin the pre-split distinctly.

- **Pentagon, weld two non-adjacent corners together (pre-split pin).** A
  `pentagon` with `0 → 3` (non-adjacent self-merge, §4.2's worked example). The
  chord 0–3 splits the pentagon into a triangle `(3,4,0)` and a quad
  `(0,1,2,3)`. After the weld the triangle reaps (2 distinct corners) but the
  quad rebuilds to the **surviving triangle `(1,2,3)`** (3 distinct corners).
  This is the case that actually distinguishes the §4 pre-split: *with* §4 a
  triangle survives, *without* §4 the whole pentagon hits §5.3's self-touch bail
  and drops, leaving no sub-face. The surviving triangle is the regression pin.

- **Single triangle, weld two corners together.** A `tri` with `0 → 1`: the
  triangle drops below 3 corners and vanishes (§5.2 reap), leaving a single
  edge between the surviving verts. Pins the degenerate-face drop.

- **Pointmerge-style: three coincident-target verts.** Several sources mapping
  to one target with and without `use_centroid` — pins the cluster centroid
  (§3.3) and the many-to-one rebuild.

- **Bowtie, weld the two outer corners of one wing.** A non-manifold input
  (`bowtie`) welding two verts that share no edge — pins the
  "arbitrary, possibly-disconnected map entry" path: no face self-merges, the
  two verts just fuse and any edge between them (none, here) is irrelevant.

- **Duplicate-face outcome.** Welding so two faces' rebuilt rings coincide —
  pins §5.3 duplicate adoption (the pre-existing face is kept, the rebuilt
  duplicate dropped).

- **A key with several values.** Maps in which the last value is not the one used (§1.1): two
  and three values of one key, two such keys in one map, a key on a face with `use_centroid`,
  and maps where the value used is the key itself or another key. An edge at the key shows
  which value was used.

- **`use_centroid` true vs false contrast.** Same fixture and map, toggling
  `use_centroid`: the survivor position differs (midpoint vs target-position)
  while the topology is identical. The contrast pin makes the centroid row
  meaningful.

The shared-edge collapse case and the pentagon self-merge case together
exercise the two structural axes unique to weld-verts: the edge-collapse path
(shared with the high-level collapse operator) and the self-pinch pre-split path
(shared with nothing else).

---

## 11. Relationship to neighbouring operators

- **find-doubles / remove-doubles** are the *map builders* in front of
  weld-verts. find-doubles scans for verts within a distance threshold and
  emits a `targetmap` (each duplicate → a chosen survivor) **without** merging;
  remove-doubles is find-doubles immediately followed by a weld-verts on that
  map. Both rely on weld-verts for the actual surgery, so the contract here is
  what they inherit.

- **pointmerge** maps every selected vert to one shared target (often the
  selection centroid) and welds — a special case of the many-to-one cluster.

- **collapse** (the edge-collapse operator) welds an edge's two endpoints
  together — a one-entry weld whose edge collapses per §5.1. It is the smallest
  possible weld.

- **mirror / symmetrize** build a reflected copy of one side, then weld the
  reflected verts onto their originals at the symmetry plane (within a merge
  distance), reusing weld-verts to stitch the seam.

- **dissolve-verts** ([`DISSOLVE_VERTS.md`](DISSOLVE_VERTS.md)) is a *different*
  removal: it merges the fan *around* a vert into one face and removes the vert,
  whereas weld-verts moves a vert *onto another vert*. Dissolve preserves the
  silhouette and re-stitches; weld fuses two distinct verts into one. They share
  the deferred-delete discipline and the degenerate-face reaping invariant but
  not the surgery.
