# RM.62 Inset one seam

## Reading task

Where do the two copies slide, and which edge gains a wall?
In [Inset §5.6](../../operators/INSET.md#56-one-seam-boundary-verts-the-mesh-boundary-case),
find the shared edge of the two quads. Follow each copy along its
own rail and trace the wall back to its first corner.

The review covers the 1440 × 2880 PNG and
[light WebP](../../assets/illustrations/inset-one-seam-light.webp),
the 780 px preview and ten captures of the built guide. At both
390 × 844 and 1440 × 2100 CSS px, the captures show colour,
grayscale, the caption and two views with the image hidden,
one with Text diagram open and one closed.

## Identity audit

The seam runs from v1 to v2. On the tagged side, follow the
lower rail from v1 to v0 and the upper one from v2 to v3.
The copy of v1 moves from (0, −2.5) to (−1.5, −2). The copy of
v2 moves from (0, 3) to (−1.5, 2.25). Each lands halfway to its
neighbour. The displacement vectors are (−1.5, +0.5) and
(−1.5, −0.75) respectively. Both copies end 1.5 units from
the original seam, measured perpendicular to it.

| Panel | Face | From the head through return | Loops in order | Opaque fill, RGB |
|---|---|---|---|---|
| Before | f0 | v0 → v1 → v2 → v3 → v0 | A0, A1, A2, A3 | 203, 226, 241 |
| Both | f1 | v1 → v4 → v5 → v2 → v1 | B0, B1, B2, B3 | 225, 217, 239 |
| After | f0 | v0 → v1' → v2' → v3 → v0 | A0, A1, A2, A3 | 203, 226, 241 |
| After | wall | v2' → v1' → v1 → v2 → v2' | W0, W1, W2, W3 | 205, 230, 219 |

The lower rail keeps v0 and replaces v1 with v1'. The upper
rail keeps v3 and replaces v2 with v2'. Each retains its
original endpoint slots. The left edge v3–v0 and all four
edges of f1 keep their endpoints.

The rails anchor v1 and v2 before separation. The tagged fan
at each end starts with its rail. Reverse reattachment puts
the seam copy first at both primed vertices. The original seam
anchors v1 and v2 after the split.

| Shared edge | Uses | Radial walk from entry |
|---|---|---|
| Before, v1–v2 | A1 goes up and B3 goes down | B3 → A1 → B3 |
| After, v1'–v2' | A1 goes up and W0 goes down | W0 → A1 → W0 |
| After, v1–v2 | W2 goes up and B3 goes down | W2 → B3 → W2 |

The wall adds its closing edge v2–v2' first and v1'–v1 second.
The two short edges run along the original rail lines. The
heavy segments still bound f0 alone. No wall spans either rail.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two heavy rails on f0 slope in different directions. In After they end at the primed dots. Only the strip between the two vertical seam edges gains a face. | Pass |
| Preserves the text diagram | The image links to itself and the alt text describes both slides and the wall. The italic caption gives the flags, halfway points and closed wall cycle. With the image hidden, Text diagram reveals the original six names, tag, seam and lower rail. The paragraph below identifies both rails. | Pass |
| Keeps only needed text | The two headings distinguish input and result. The shared edge and lower rail need names only above. Repeating the left four vertex names and both face names locates the split. The two primes and wall identify the additions. | Pass |
| Identifies each label's target | The seam label begins beside the vertical edge, well above f1. The rail label lies below the lower slope, between the endpoint labels. Each face name lies inside its own quad. Both primes clear their dots and the thin wall edges. No leader is needed. | Pass |
| Uses spatial information | The same v1 and v2 mark the ends of f1 in both panels. From them the lower slide rises left and the upper slide falls left. The copied edge stays parallel to the original. | Pass |
| Shows the correct topology | All six original vertices, seven edges, two faces and eight loops survive. Two vertices, three edges, one face and four loops appear. The tables above show the face cycles and paired uses. Nothing is deleted. | Pass |
| Explains displaced geometry | The primed vertices lie where the heavy rails end and the lighter wall sides begin. Following each lighter side returns to its matching original dot. The slides are the inset result. There is no exploded view. | Pass |
| Distinguishes different relationships | In grayscale each heavy rail remains distinct from the short thin edge continuing to the original seam. Two thin vertical strokes enclose the wall. The caption identifies the heavy rails without a separate key. | Pass |
| Controls overlap | The text box for v0 comes closest to the lower rail. The 1 in v1 comes closest to a dot. The three edges at each wall corner meet at a dot. No strokes cross or carry loop arrows. | Pass |
| Keeps identities and style consistent | **Identity.** Both face names and all original positions persist. Only v4 and v5 lose their labels. **Style.** The original tints stay fixed. The opaque blue, purple and green and the heavy strokes match [RM.60](grid-fill-quads.md). Here the caption assigns the heavy strokes to the rails. | Pass |
| Fits the document | At 358 and 893 CSS px wide, both panels fit above the caption. The vertical seam and skewed outer edges fill the frame while leaving room for v2 above and v1 below. The caption keeps the wall cycle on one line at both widths. | Pass |
| Reads on a phone | At 390 CSS px the prime on v1' stays clear of the sloping wall edge. Both slides, the return to v2' and the unchanged outline of f1 are readable without zoom or sideways scrolling. Even the expanded sketch fits. | Pass |

## Clearance measurements

The projected text box for v0 clears the lower rail by 5.9 CSS px
on the phone and 14.7 on desktop. The boxes for v1' and v2'
clear the adjoining wall sides by 7.3 and 7.7 CSS px on the
phone and 18.2 and 19.2 on desktop.

In the grayscale captures, counting pixels below 170 in luma
as marks, the shortest distance between visible text and the
mesh runs from the digit in v1 to its dot. The gap measures
6.7 CSS px on the phone and 16.2 on desktop. The prime on
v1' clears the lower wall side by 7 and 18.4 CSS px respectively.

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | Upper | Identify the input | Two quads | Centred above v2 | Keep |
| v0 | Upper | End the lower rail | Lower left dot | Below dot | Keep |
| v1 | Upper | Start the lower slide | Bottom of seam | Below dot | Keep |
| v2 | Upper | Start the upper slide | Top of seam | Above dot | Keep |
| v3 | Upper | End the upper rail | Upper left dot | Above dot | Keep |
| v4 | Upper | Match the sketch's lower right corner | Lower right dot | Below dot | Keep |
| v5 | Upper | Close the far side of f1 | Upper right dot | Above dot | Keep |
| rail | Upper | Identify the heavy stroke | v0–v1 | Below midspan | Keep |
| seam | Upper | Identify the only shared edge | v1–v2 | Right of edge, above midpoint | Keep |
| f0 | Upper | Find the tagged face | Left quad | Centred inside | Keep |
| f1 | Upper | Find the untagged neighbour | Right quad | Centred below seam label | Keep |
| After | Lower | Identify the result | Three quads | Between divider and v2 | Keep |
| v0 | Lower | Find the fixed end of the shortened lower rail | Lower left dot | Below dot | Keep |
| v1 | Lower | Locate the lower original corner | Bottom of original seam | Below dot | Keep |
| v2 | Lower | Locate the upper original corner | Top of original seam | Above dot | Keep |
| v3 | Lower | Find the fixed end of the shortened upper rail | Upper left dot | Above dot | Keep |
| v1' | Lower | End the lower slide | Bottom of seam copy | Just left of centre below dot | Keep |
| v2' | Lower | End the upper slide and start the wall cycle | Top of seam copy | Just left of centre above dot | Keep |
| f0 | Lower | Identify the surviving inset face | Narrower left quad | Centred inside | Keep |
| f1 | Lower | Check the untouched neighbour | Right quad | Same centre as above | Keep |
| wall | Lower | Count the single new quad | Strip between seams | Centred inside | Keep |

## Automated checks

The packed light scene matches the fixture and eleven source
snapshots. The check verified 21 text objects, the two midpoint
positions, the unchanged original positions, face heads, loop
identities, highlights, disk anchors and radial entries. The
PNG and WebP match pixel for pixel.

The strict site build passed. The original fence matches byte
for byte. The built article preserves all 23 code blocks, six
tables and previous links. Opening and closing Text diagram
at both widths toggles only the §5.6 sketch.

## Verdict

**Pass.** The illustration-reviewer passed all twelve checks
and kept all 21 labels. The doc-reviewer confirmed the settings,
six fixed vertices, unchanged f1, halfway slides, single wall
and element counts against the fixture and guide. The review
covered all ten page captures and the unchanged text diagram.
