# RM.36 Bevel tee runs

## Reading task

Which two selected edges at O in
[Bevel §8.6.3.1(6) A.7](../../operators/bevel/08-06-03-01-6-handedness.md)
form a single run? Follow the crease through O and locate the
other run between the two flat quads.

Inspected the [light WebP](../../assets/illustrations/bevel-tee-runs-light.webp)
at 1440 × 2400 and its 780 × 1300 preview. The built page at
390 × 844 (2×) and 1440 × 2100 (1×) shows the image at about
356 × 593 and 891 × 1485 CSS px inside the border.

## Fold and continuation

Both panels look from (6, −2, 8) toward O with A–O–B horizontal.
F_low rises at 45° from that line to R and S. Its two side edges
change direction at A and B in projection. The shared edge O–C
stays in the plane of F_ul and F_ur.

| Face | Boundary | Plane |
|---|---|---|
| F_low | R → S → B → O → A → R | z = −y |
| F_ul | A → O → C → P → A | z = 0 |
| F_ur | O → B → Q → C → O | z = 0 |

At O the two halves of the crease continue into each other. Neither
continues into the perpendicular branch. At a grayscale cutoff of
185 out of 255, O–C measures about 3 CSS px across above and 2 below
on the phone. A–O measures about 3 in both views. The underscores
of E_L and E_R come closest to the crease. The nearest pixel centres
are 8 CSS px apart on the phone and 20 on desktop.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | The three heavy spokes meet at O above. Below, E_L and E_R stay heavy along one run and E_T forms its own run. | Pass |
| Preserves the text diagram | The linked image and italic caption identify the runs. Text diagram expands to the original plan with both plane equations. The face lists and fold explanation stay outside. | Pass |
| Keeps only needed text | The headings key selection and grouping to the caption. R and S locate the rise above. The three edge names distinguish the runs below. | Pass |
| Identifies each label's target | E_L and E_R sit above their own crease halves. E_T sits to the right of the branch interior, clear of C and O. | Pass |
| Uses spatial information | Both views show the bends P–A–R and Q–B–S where the pentagon rises at 45° from the flat quads. | Pass |
| Shows the correct topology | All eight vertices, ten edges and the three face walks above survive. The two runs share O. | Pass |
| Explains displaced geometry | Coordinates stay fixed and there is no inset. | N/A |
| Distinguishes different relationships | In grayscale on the phone, O–C changes from about 3 to 2 CSS px. The crease stays heavy. The caption confirms that O–C still receives a bevel. | Pass |
| Controls overlap | The E_L and E_R underscores clear the crease by 8 CSS px on the phone and 20 on desktop. The dot at O joins all three strokes. No edges cross. | Pass |
| Keeps identities and style consistent | The blue pentagon, lavender left quad and mint right quad retain their tints and opacity. The dots and headings match RM.35. | Pass |
| Fits the document | At 356 and 891 CSS px inside the border both bends remain clear. All three faces fit in each view. | Pass |
| Reads on a phone | The lighter branch and all three underscores read at 390 CSS px without zoom or sideways scrolling. The expanded original plan scrolls independently. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify selection | first view | centred above | Keep |
| A | upper | locate the left bend | left terminal | left of dot | Keep |
| O | upper | locate the junction | shared vertex | below dot | Keep |
| B | upper | locate the right bend | right terminal | right of dot | Keep |
| C | upper | identify the branch end | flat seam terminal | above dot | Keep |
| R | upper | trace the rise from A | raised left corner | below dot | Keep |
| S | upper | trace the rise from B | raised right corner | below dot | Keep |
| After | lower | identify grouping | second view | centred below divider | Keep |
| A | lower | locate the end of E_L | left terminal | left of dot | Keep |
| O | lower | see where the runs meet | junction | below dot | Keep |
| B | lower | locate the end of E_R | right terminal | right of dot | Keep |
| C | lower | identify the end of E_T | branch terminal | above dot | Keep |
| E_L | lower | identify the left half of the run | A–O | above middle | Keep |
| E_R | lower | identify the right half of the run | O–B | above middle | Keep |
| E_T | lower | locate the separate run | O–C | right of interior | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 59 objects. The
packed panels share the same eight vertices, ten edges, thirteen
loops and three face walks. Only E_T loses its highlight. The
scene has fifteen labels. All eleven source snapshots match disk.

The strict build passed. The article retains all fourteen code
blocks, five tables and previous link targets. At both widths the
face lists and the explanation of the fold remain visible with the
plan open and closed.
