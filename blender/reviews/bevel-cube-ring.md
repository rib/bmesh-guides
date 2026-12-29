# RM.35 Bevel cube ring

## Reading task

Which two boundverts at V in
[Bevel §8.6.3.1(6) A.2.1(vi)](../../operators/bevel/08-06-03-01-6-handedness.md)
have equal height? Locate the pair across e_z and trace the three
sectors using the table below the figure.

Inspected the [light WebP](../../assets/illustrations/bevel-cube-ring-light.webp)
at 1440 × 2400 and the 780 × 1300 preview. The built page at
390 × 844 (2×) and 1440 × 2100 (1×) shows the image at about
356 × 593 and 891 × 1485 CSS px inside the border.

## Placement

Look from V toward the centre along the cube diagonal. The screen
axes are parallel to (1, 1, 0) and (1, −1, 2). The unlabelled dots
0.5 units along −x, +y and +z mark the crop on the three spokes.
At offset 0.25 the two points beside e_z have the same screen height
and the same z. B_1 has the same z as V but appears below it.

| Point | Position | Between | Next sector crosses |
|---|---|---|---|
| B_0 | (0.75, −1, −0.75) | e_x and e_z | e_x |
| B_1 | (0.75, −0.75, −1) | e_x and e_y | e_y |
| B_2 | (1, −0.75, −0.75) | e_y and e_z | e_z |

The sector order is B_0 → B_1 → B_2 → B_0. The figure leaves
the points separate so it makes no assumption about the number of
intermediate samples. In grayscale at a cutoff of 185 out of 255,
the closest ink lies between the upper left of V and e_x. The
nearest pixel centres are 9.3 CSS px apart on the phone and
22.8 on desktop.

## Checklist

| Check | Observation | Result |
|---|---|---|
| Supports the passage | B_0 and B_2 lie level across e_z at z = −0.75. B_1 lies below V in the image but shares its z = −1. | Pass |
| Preserves the text diagram | The self-linked alt text and italic caption locate the three points. Text diagram expands to all three coordinate rows. The directions and sector table stay outside. | Pass |
| Keeps only needed text | The headings tie the panels to the caption. V and the spoke labels establish the frame above and locate the three sectors below. | Pass |
| Identifies each label's target | The spoke names sit beside the interior of each stroke. Each B label sits outside its own dot, clear of V and the spokes. | Pass |
| Uses spatial information | Matching frames let the reader place each point in a gap and compare heights across e_z. | Pass |
| Shows the correct topology | All three spokes from V survive. The three added dots have no edges. Follow B_0 → B_1 → B_2 → B_0 across e_x, e_y and e_z. | Pass |
| Explains displaced geometry | Both panels use the same diagonal view. The caption identifies the unlabelled dots 0.5 units from V as crop marks. | Pass |
| Distinguishes different relationships | The three larger, darker dots remain isolated from the spokes in grayscale. The crop dots still touch their strokes. | Pass |
| Controls overlap | The upper left of V clears e_x by 9.3 CSS px on the phone and 22.8 on desktop. The three spokes meet only at V. | Pass |
| Keeps identities and style consistent | The spoke names stay fixed. The headings, strokes and larger dark dots match RM.33. No face tints apply. | Pass |
| Fits the document | Both panels fit at 356 and 891 CSS px inside the border. The lower B_1 label clears the border. | Pass |
| Reads on a phone | At 390 CSS px the underscores, B_1 and crop dots remain distinct without zoom. The expanded code scrolls independently. | Pass |

## Label inventory

| Text | Panel | Value | Target | Position | Decision |
|---|---|---|---|---|---|
| Before | upper | identify the reference in the caption | cropped spokes | centred above | Keep |
| V | upper | locate the origin of the offsets | junction | below dot | Keep |
| e_x | upper | identify −x | lower left spoke | above its interior | Keep |
| e_y | upper | identify +y | lower right spoke | above its interior | Keep |
| e_z | upper | identify +z | upright spoke | right of its interior | Keep |
| After | lower | identify placement in the caption | three added points | centred below divider | Keep |
| V | lower | compare the points with the original corner | junction | below dot | Keep |
| e_x | lower | locate the B_0 → B_1 crossing | lower left spoke | above its interior | Keep |
| e_y | lower | locate the B_1 → B_2 crossing | lower right spoke | above its interior | Keep |
| e_z | lower | locate the B_2 → B_0 crossing | upright spoke | right of its interior | Keep |
| B_0 | lower | start the ring | upper left dot | left of dot | Keep |
| B_1 | lower | locate the point at z = −1 | bottom dot | below dot | Keep |
| B_2 | lower | compare height with B_0 | upper right dot | right of dot | Keep |

## Automated checks

The isolated scene passed `verify_scene.py` with 32 objects. The
packed scene has the same three cropped spokes in each panel, empty
radials and thirteen text objects. Only the three added points are
highlighted. Projecting the marker centres through the camera
rotation gives equal heights for B_0 and B_2. All eleven source
snapshots match disk.

The strict build passed. The article retains all fourteen code
blocks, five tables and previous link targets. At both widths
the input directions and sector table remain visible with the
coordinate disclosure open and closed.
