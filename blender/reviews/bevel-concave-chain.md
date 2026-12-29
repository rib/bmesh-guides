# RM.37 Bevel concave chain

## Reading task

Which samples move when step 5 reflects the working chain in
[Bevel §8.6.4](../../operators/bevel/08-06-04-spacing-and-parity.md#concave-worked-chain)?
Follow each index from the convex chain to the notch. The larger dot
marks the sample that moves farthest.

Inspected the [light WebP](../../assets/illustrations/bevel-concave-chain-light.webp)
at 1440 × 2400 and its 780 × 1300 preview. The built page at
390 × 844 (2×) and 1440 × 2100 (1×) shows the image at about
356 × 593 and 891 × 1485 CSS px inside the border.

## Reflection

The horizontal axis measures u to the right and the vertical axis
measures v upward in both panels. The final reflection across
u + v = 1 sends (u, v) to (1 − v, 1 − u).

| Index | Before (work) | After (out) | Decrease in each component |
|---|---|---|---|
| 0 | (0,1) | (0,1) | 0 |
| 1 | (0.37077,0.90435) | (0.09565,0.62923) | 0.27512 |
| 2 | (0.68377,0.68377) | (0.31623,0.31623) | 0.36754 |
| 3 | (0.90435,0.37077) | (0.62923,0.09565) | 0.27512 |
| 4 | (1,0) | (1,0) | 0 |

The closest ink is the closing parenthesis of 1 (work) and the
chord from 1 to 2. At a grayscale cutoff of 185 out of 255, the
nearest pixel centres are 5 CSS px apart on the phone and 12.5 on
desktop.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The larger dot at 2 moves farthest as the outward bow becomes a notch. | Pass |
| Preserves the text diagram | The self-linked image names the fixed and moving samples in its alt text. The italic caption maps both panels to the tables. Text diagram expands to the complete comparison in its original order. | Pass |
| Keeps only needed text | The headings identify the stages of step 5. The numbers match the tables. The qualifiers distinguish the working and emitted coordinates. | Pass |
| Identifies each label's target | Each number sits beside one dot. The names at 2 sit on opposite sides of the two bends and clear the chords. | Pass |
| Uses spatial information | The aligned endpoints let the reader compare the three interior positions at one scale. | Pass |
| Shows the correct topology | Follow 0 → 1 (work) → 2 (work) → 3 (work) → 4 above and 0 → 1 (out) → 2 (out) → 3 (out) → 4 below. Each path stops at 4. Only the endpoints coincide. Each panel has its own four chords. | Pass |
| Explains displaced geometry | Matching indices trace the reflection down and left for each interior sample. The caption gives the reflection line. | Pass |
| Distinguishes different relationships | Both larger, darker middle dots stand out against the muted chords in grayscale. | Pass |
| Controls overlap | The closing parenthesis of 1 (work) clears chord 1–2 by 5 CSS px on the phone and 12.5 on desktop. No chords cross. | Pass |
| Keeps identities and style consistent | Both paths start at the upper left, at (0,1). The headings, indices and muted strokes follow RM.33. No face tints apply. | Pass |
| Fits the document | At 356 and 891 CSS px inside the border, both panels fit between the worked example lead and the caption. The next section remains visible with the disclosure shut. | Pass |
| Reads on a phone | The narrow 1 and both middle dots read without zoom or sideways scrolling at 390 CSS px. The expanded code blocks scroll independently. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the second table | working chain | centred above | Keep |
| 0 | upper | fixed start | upper left endpoint | left | Keep |
| 1 (work) | upper | first working sample inside the chain | first bend | below left | Keep |
| 2 (work) | upper | locate the largest displacement | larger dot | above right | Keep |
| 3 (work) | upper | last working sample inside the chain | last bend | left | Keep |
| 4 | upper | fixed end | lower right endpoint | right | Keep |
| After | lower | identify the first table | emitted chain | centred below divider | Keep |
| 0 | lower | align the start | upper left endpoint | left | Keep |
| 1 (out) | lower | locate the reflection of 1 | first bend | right | Keep |
| 2 (out) | lower | find the deepest sample | larger dot | below left | Keep |
| 3 (out) | lower | locate the reflection of 3 | last bend | above right | Keep |
| 4 | lower | align the end | lower right endpoint | right | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 32 objects.
The packed coordinates satisfy the reflection at all five indices.
Both chains have four consecutive edges with empty radials. Only
index 2 has diameter 0.1495 scene units in each panel. The other
dots measure 0.13. All twelve labels match their panel and all
eleven source snapshots match disk.

The strict build passed. The article retains all fifteen code
blocks, original prose and previous link targets. Both widths keep
the worked example and fingerprint anchors outside the disclosure.
The emitted coordinates precede the working coordinates inside it.
