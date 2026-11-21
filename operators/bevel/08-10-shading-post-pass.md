# 8.10 The shading post-pass: `harden_normals` and `face_strength_mode`

Two of the §8 parameters do not touch geometry at all. After the whole bevel has
been built and positioned — all ring verts placed, all chamfer strips and corner
caps stitched, all fills filled — a final **shading post-pass** runs that writes
only *attributes*. It creates no vertex, edge, or face and moves nothing. It is
the last of the §8.1 "independent of the patch machine" facets: it consumes the
finished mesh, whatever segment count produced it, and stamps per-face and
per-loop customdata. `harden_normals` and `face_strength_mode` are independent of
each other (either, both, or neither may run) and independent of the fill.

Both effects classify every face by its **bevel provenance** — the same
face-provenance distinction §6.6.1 draws when deciding which face inherits which
material, re-grouped into the four kinds the post-pass keys on. (§6.6.1 classifies
only the new and re-stitched faces; here we fold junction-patch corners into
corner-cap and profile strips into chamfer-strip, and add an explicit
untouched-original category §6.6.1 has no need to name. It is a compatible
re-grouping of the same underlying provenance, not a verbatim reuse of §6.6.1's
list.) The four kinds:

- **untouched original** — a face no part of the bevel touched; its boundary and
  attributes are exactly as they were on input.
- **reconstructed original** — an original face that *survived* but had one or
  more of its corners re-stitched off the removed vertex/edge onto ring verts
  (§6.1). It keeps its face identity and its per-face attributes; only its
  boundary loop changed.
- **corner-cap face** — a face newly created to close off a beveled *vertex*
  (the vertex-bevel cap of §5, or a corner fill of §6.1 / the vmesh corner of
  §8).
- **chamfer-strip face** — a face newly created *along* a beveled *edge* (the
  edge-bevel strip of §7, or a profile strip face at multi-segment, §8.2).

An implementation needs a way to recover this kind for any face after the build —
a small per-face tag recorded at creation time, carrying the same face-provenance
information §6.6.1's material inheritance keys on (§6.6.1 resolves provenance at
face-creation time rather than positing a persistent stored tag, but the same
distinction is what a post-pass tag records), defaulting to "untouched original"
for any face the bevel never recorded.

Neither effect is gated on `segments`: at one segment the caps and strips are the
§6.1 / §7 faces; at `segments ≥ 2` they are additionally the profile-fill faces,
but every fill face still classifies as corner-cap or chamfer-strip, so the same
rules apply with no new algorithm — only more faces to visit.

## 8.10.1 `face_strength_mode` — the per-face weighted-normal strength tag

`face_strength_mode` stamps a single integer onto each face into a dedicated
**face-domain 32-bit-integer customdata layer**. Downstream, a weighted-normal
pass reads that integer to decide which faces *dominate* a shared vertex's
normal: a face with a higher strength wins the vertex normal over a lower-strength
neighbour. The bevel's job is only to *write* the strengths; nothing in bevel
consumes them.

**The three strength levels**, mapped from face kind. The exact sentinel values
are part of the observable layer (a compatible implementation must write the same
integers, not merely the same ordering):

- **weak** = `-16384`
- **medium** = `0`
- **strong** = `+16384`

**The kind → strength map:**

| Face kind | Strength written |
|---|---|
| corner-cap | weak (`-16384`) |
| chamfer-strip | medium (`0`) |
| reconstructed original | strong (`+16384`) |
| untouched original | strong (`+16384`) |

So the new bevel surface is made *weaker* than the surrounding solid: caps
weakest, chamfer strips next, and the untouched/reconstructed body strongest —
which makes the body's normals dominate the shading at the seams where they meet
the bevel.

**The layer.** The values live in a named face customdata layer under a **fixed
conventional name** shared with the weighted-normal consumer
(`"__mod_weightednormals_faceweight"`); an implementation must use that same name
so the producer and consumer agree. If the layer is not already present on the
mesh it is added first, initialised to `0` (the medium sentinel) on every face,
and then the stamped faces are overwritten.

**The `mode` gate** decides *which* face kinds actually get stamped. The four
modes form a nested inclusion — each stamps a superset of the previous — running
from "stamp nothing" to "stamp every face". Treating the modes as an ordered
scale `NONE (0) < NEW (1) < AFFECTED (2) < ALL (3)`:

| Face kind | Strength | Stamped when `mode` is at least |
|---|---|---|
| corner-cap | weak | `NEW` |
| chamfer-strip | medium | `NEW` |
| reconstructed original | strong | `AFFECTED` |
| untouched original | strong | `ALL` |

- **`NONE`** — the pass does not run; no layer is created and no face is stamped.
- **`NEW`** — stamp only the *newly-created* bevel faces (corner-cap → weak,
  chamfer-strip → medium). Reconstructed and untouched originals are left at the
  layer default.
- **`AFFECTED`** — additionally stamp the reconstructed originals (strong): the
  faces the bevel *altered* but did not create. Untouched originals stay at
  default.
- **`ALL`** — additionally stamp the untouched originals (strong) too, so every
  face in the mesh carries an explicit strength.

A face whose kind is below the mode's threshold is **not written** — it keeps the
layer's default (`0`), which is *not* the same as being explicitly stamped medium
unless it is a chamfer strip. Under `NEW`, for instance, a reconstructed original
reads `0` because it was skipped, while a chamfer strip reads `0` because it was
stamped medium; the two are indistinguishable in the final layer, which is the
intended behaviour (the consumer only needs the relative levels the mode chose to
express).

Unlike `harden_normals` (below), this pass has **no offset gate** of its own: it
runs whenever `mode ≠ NONE`. (A zero-offset bevel builds no new faces, so only
reconstructed/untouched originals would exist to stamp, but the pass still runs.)

**Equivalence.** Two implementations agree on this axis iff, for every face
matched by the mesh isomorphism ([`../MESH_COMPARISON.md`](../../MESH_COMPARISON.md)),
the face-strength layer carries the same integer — including faces left at the
default `0`. This is a **face-domain integer customdata** comparison, so a
canonical form that captures only topology cannot see it: pinning this axis
requires reading the named strength layer per face.

## 8.10.2 `harden_normals` — hardening the loop split-normals across the bevel

`harden_normals` writes **per-loop custom split normals** so the flat new bevel
faces read as a crisp, hard-shaded transition while the surrounding original
surface keeps its smooth shading. Like §8.10.1 it changes only attributes — the
per-loop custom-normal layer — never topology or positions.

**Preconditions / gate.** Two conditions must hold for the writeback to take
effect:

1. **Nonzero offset.** A zero-offset bevel built no new geometry, so the pass
   bails immediately.
2. **Custom split normals in use (the gate).** The *effect* only manifests when
   the mesh is in the custom-split-normal / auto-smooth regime — i.e. the mesh is
   configured to store per-loop custom normals at all. If it is not, hardening has
   nowhere meaningful to write and the pass produces no visible change; this is the
   single condition that decides whether harden applies. Do not conflate this gate
   with the construction step below: the *presence or absence of already-populated
   custom-normal data* does not abort the pass, and the pass does not itself create
   the persistent custom-normal layer as a way of "turning on" the regime — it is
   the mesh's smooth-normal configuration that gates.

   Given the gate passes, there is a **construction step** that runs regardless of
   whether custom-normal data existed beforehand. The pass works against a runtime
   loop-normal-*space* frame array (the per-loop reference frames described below),
   and that frame array is always (re)built freshly for this pass from the current
   face/vertex normals — it is transient working state, not the stored layer.
   Building those frames naively would smooth the loop-normal spaces *across* the
   new bevel boundaries and lose the intended hardness, so **before** the frame
   array is built the boundary edges between a *smooth reconstructed original face*
   and an *adjacent new bevel face* are marked **sharp** (the same seam edges §6.7
   reasons about). With those edges sharp, the frame construction treats them as
   splits and keeps each side's loop-normal space independent, which is what lets
   the subsequent writeback record a crisp transition rather than a blended one.

**The loop-normal-space / smooth-fan machinery an implementor must model.** Each
face corner (loop) carries a normal. Around a vertex, a maximal run of
smooth-shaded faces uninterrupted by a sharp edge (or by the auto-smooth angle
threshold) forms a **smooth fan**: all loops in that fan share one blended normal
at the vertex, while a sharp edge *splits* the fan so each side gets its own
normal. Each loop has a **normal space** — a small per-loop reference frame that
encodes how a custom normal is stored *relative to* the fan's default normal,
rather than as a raw world vector. Writing a hardened custom normal is therefore
two steps: (1) decide the desired **world-space** normal for the loop, then
(2) encode that world vector into the loop's normal space and store the encoded
value in the per-loop custom-normal layer at that loop's index. Before any of
this the pass refreshes the face and vertex normals so that each face's flat
normal and each vertex's smoothed normal are current.

**Which loops are hardened, and to what.** Only loops belonging to the *new*
bevel faces (corner-cap and chamfer-strip kinds) are written; loops of
reconstructed and untouched originals are left untouched. For a hardened loop the
target world normal is chosen to make the new face read flat **and** to match the
neighbouring original surface exactly where they meet. The choice keys on the two
faces adjacent to the loop *around its own vertex* — walk one step clockwise and
one step counter-clockwise through the loop's vertex fan to reach the previous
and next fan faces, and classify each by kind:

- **Chamfer-strip loop.**
  - If the fan neighbour on the relevant side is another **chamfer-strip** across
    a **length-running strip edge** (see "long edges" below), assign the
    **normalized average of the two strips' flat face normals**. This blends
    adjacent chamfer strips smoothly *along* the bevel's length while keeping each
    cross-section flat.
  - If the fan neighbour across a length-running edge is a **reconstructed
    original**, assign **that reconstructed face's flat normal**, so the chamfer's
    edge matches the original surface precisely at the seam.
- **Corner-cap loop.**
  - If **both** fan neighbours are also corner-cap faces, assign the **vertex's
    own smoothed normal** — the corner reads as a smooth rounded point among the
    cap faces.
  - If a fan neighbour is a **reconstructed original**, assign **that face's flat
    normal**, matching the original surface at the corner seam.
  - Otherwise (a mixed cap/strip neighbourhood) look one fan-step *further* out
    and apply the same principle one ring outward: if the further face is a
    reconstructed original reached across chamfer strips, take that reconstructed
    face's flat normal; if the loop sits between two chamfer strips, take the
    normalized average of those two strips' flat normals. The governing principle
    throughout is identical: **match the adjacent original surface where one exists;
    where none does, blend the two chamfer strips that flank the loop, and where
    the corner is enclosed entirely by cap faces, use the vertex's own smoothed
    normal so it reads as a rounded point.**

**Long edges.** Along a chamfer strip, distinguish the two edges that run *along*
the bevel (connecting successive cross-sections, i.e. the strip's lengthwise
boundaries) from the two that run *across* it (the cross-section chords). Only the
lengthwise ("long") edges gate the average-vs-copy choice above, because they are
the edges separating a chamfer face from its lengthwise fan neighbour; the
cross-section edges separate it from the *next segment* of the same strip, which
is not a shading boundary. An implementation tags the long edges at strip-build
time (they emanate from the strip's two bevel-corner verts) so the post-pass can
recover which fan step is the one that matters.

**Equivalence.** Two implementations agree on this axis iff, for every loop of a
matched new bevel face, the stored custom normal *decodes* to the same world
normal within tolerance. Because the value lives in the per-loop custom-normal
layer and is stored relative to a per-loop frame, the comparison must read that
layer (and know each loop's normal space) — a topology-only canonical form is
blind to it, exactly as in §8.10.1.

**Scope.** This is a leaf pass with no dependency on the vmesh patch machine
(§8.1): it visits whatever new faces exist. At one segment those are the §6.1 cap
and §7 strip faces; at `segments ≥ 2` the profile-fill faces join them but
classify as corner-cap or chamfer-strip, so the rules above extend unchanged. It
is independent of `face_strength_mode` (§8.10.1) — the two post-passes touch
disjoint customdata (per-loop normals vs a per-face integer) and may run in either
order.
