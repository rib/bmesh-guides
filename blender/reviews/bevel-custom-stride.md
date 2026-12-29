# RM.33 Bevel custom stride

## Reading task

Where does output sample 2 fall when the round in
[Bevel §8.6.3.1(4).4](../../operators/bevel/08-06-03-00-custom-profile.md#custom-profile-evaluation-model)
reads every other entry of the eight-segment LATE_TURN chain?
Compare the larger dot with the one from sampling four segments directly.

Inspected the [light WebP](../../assets/illustrations/bevel-custom-stride-light.webp)
at 1440 × 2400 and the 780 × 1300 preview. Checked the built page in
colour and grayscale at 390 × 844 (2×) and 1440 × 2100 (1×). The image
inside its border measures about 324 × 540 and 835 × 1391 CSS px.

## Widget coordinates

| Output k | Entry in doubled | Before (stride) | After (fresh) |
|---|---|---|---|
| 0 | 0 | (1,0) | (1,0) |
| 1 | 2 | (0.85,0.10) | (0.85,0.10) |
| 2 | 4 | (0.39732,0.22463) | (0.20000,0.35000) |
| 3 | 6 | (0.08497,0.54838) | (0.06134,0.65262) |
| 4 | 8 | (0,1) | (0,1) |

The round reads the upper chain. The lower chain comes from a separate
evaluation. Follow 0 → 1 → 2 (stride) → 3 (stride) → 4 above and
0 → 1 → 2 (fresh) → 3 (fresh) → 4 below. Both paths stop at 4.
Only the first chord shares both endpoints across the two views.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The two larger dots locate output 2. The stride puts it 0.19732 widget units farther right, about 42 CSS px on the phone. | Pass |
| Preserves the text diagram | The linked image names both changes in its alt text. The italic caption gives the index mapping and x difference. Text diagram expands to both original rows with the measurement. | Pass |
| Keeps only needed text | Both headings key the caption. The indices locate each sample in its row. Only the two bends that change position name the sampling method. | Pass |
| Identifies each label's target | The label for 2 centres below its dot. The label for 3 sits to the right of the last bend. The 1 above the first bend stays clear of 0 at the start. | Pass |
| Uses spatial information | At equal scale, 0, 1 and 4 align. Both 2 and 3 sit farther right and lower in the upper frame. | Pass |
| Shows the correct topology | The two open walks above have five dots and four chords each. They share 0–1. The other three chords connect different samples. No faces or loops appear. | Pass |
| Explains displaced geometry | Both chains use widget coordinates directly. No inset or projection is present. | N/A |
| Distinguishes different relationships | In grayscale the darker dots at 2 measure about 7 to 7.5 CSS px vertically on the phone, against 6 at index 1. The labels distinguish the two methods. | Pass |
| Controls overlap | The closing parenthesis of 2 (fresh) sits closest to chord 1–2. At a gray cutoff of 185 out of 255 the nearest pixel centres are 4.5 CSS px apart on the phone and 11.4 on desktop. No chords cross. | Pass |
| Keeps identities and style consistent | The three shared points keep their indices. Both panels use the muted chords and larger, darker middle dot of RM.31. No face tints apply. | Pass |
| Fits the document | At 324 and 835 CSS px the two views fit inside item 4 above the reference and consumer table. The common frame keeps both endpoints visible. | Pass |
| Reads on a phone | The narrow 1 and the thin chords remain legible at 390 CSS px without zoom or sideways scrolling. The expanded original text scrolls within its block. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | key the round’s read to the caption | strided chain | centred above | Keep |
| 0 | upper | entry 0 | start | right of dot | Keep |
| 1 | upper | entry 2 | first bend | above dot | Keep |
| 2 (stride) | upper | entry 4 | middle sample | below larger dot | Keep |
| 3 (stride) | upper | entry 6 | last bend | right of dot | Keep |
| 4 | upper | entry 8 | end | left of dot | Keep |
| After | lower | key the separate evaluation to the caption | fresh chain | centred below divider | Keep |
| 0 | lower | direct index 0 | start | right of dot | Keep |
| 1 | lower | direct index 1 | first bend | above dot | Keep |
| 2 (fresh) | lower | direct index 2 | middle sample | below larger dot | Keep |
| 3 (fresh) | lower | direct index 3 | last bend | right of dot | Keep |
| 4 | lower | direct index 4 | end | left of dot | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 32 objects. Checked
the packed coordinates, four chords in order, empty radials, twelve
text objects and marker diameters. Each larger dot measures 0.1495
scene units across, the others 0.13. All eleven source snapshots
match disk.

The strict build passed. The article retains all 27 code blocks,
the eight-row consumer table and previous link targets. Both widths
keep the disclosure inside item 4 with the reference and table
outside it. Step (5) follows the four-item list.
