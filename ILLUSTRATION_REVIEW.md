# Reviewing guide illustrations

An illustration supports a specific passage in a guide and supplements
its ASCII diagram. Read the passage, figure and diagram together.
Write down the guide section, one question the figure should help answer, and
the elements or relationships a reader needs to see. Use those as the review
criteria for the next render.

## Checklist

Review the actual render at the size it will appear in the guide. Check a
smaller reading width when the page can resize, and use the full-resolution
render to diagnose problems. Record the render reviewed, the guide passage,
the reading task, and the widths checked.

Start each row by looking for a concrete way the figure could mislead or
slow down the reader. Answer every row in writing and name the visible
feature you inspected. Use these results for the render under review:

- **Pass** when the observations support every applicable part of the check.
- **Fail** when an observed problem needs an edit. Record the problem and
  the correction, including edits planned for a later revision.
- **Pending** when a check needs information you cannot inspect yet, such
  as the final page width. Record the evidence still needed. Record any
  problem you can already see as a failure.
- **N/A** when the question does not apply to the figure. Give the reason.

| Check | What to answer in the review |
| --- | --- |
| Supports the passage | What question does the figure answer? Point to the visual evidence and say what the viewer should notice first. |
| Preserves the text diagram | Check that the linked image has descriptive alt text and an italic caption, followed by a collapsed `<details markdown>` block with `<summary>Text diagram</summary>`. With the image hidden, locate every relationship it shows in the ASCII diagram or prose. Compare labels, entry pointers and traversals through their return. |
| Keeps only needed text | Apply the removal test to the inventory. Which titles, summaries, notes, citations, or repeated labels could disappear with the reading task intact? A visible item marked **remove** or **move to prose** fails this check until the render is revised. |
| Identifies each label's target | Check the full text bounds of each label at reading size. Text that touches an outline, stroke, or another label fails. If a label could name two nearby marks, move it to clear space and use a leader. A leader naming an edge should meet its interior, clear of both endpoints. |
| Uses spatial information | What incidence, winding, depth, or change in geometry can the reader locate more easily in this view? If there is an inset, what reference or traversal does it clarify? Point to a shared element in both views. |
| Shows the correct topology | Audit the identity behind each vertex, edge, face, and loop label against its actual mark. Follow an edge to its named endpoints and a loop to its owning face and start vertex. Preserve those identities when reorienting a panel. Write down each depicted traversal through its return. For a before/after figure, identify surviving, added, and removed elements. |
| Explains displaced geometry | Where can the reader trace an inset perimeter, projection, or exploded element back to its source? Identify the marks that show the correspondence. |
| Distinguishes different relationships | Compare each key sample against the render at reading size. A sample that looks blank against the background or fails to match its marks fails the check. Record what you can still trace in grayscale using shape, stroke, and labels. |
| Controls overlap | Check the gap between each label and nearby lines, dots, and text at reading size. An overlapping label or a cluster that obscures which side each name refers to fails. For loops on a shared edge, check the projected strokes wherever their lengths overlap. Each loop needs a visible gap from its neighbors. Flag the closest pair and give the visible or measured clearance. Say how a crossing differs from a connection there. |
| Keeps identities and style consistent | Compare the same concept across every panel and the reference figure. Check display names, colors, start markers, arrow shapes, stroke patterns, and inset or projection conventions. Compare actual face tints, including opacity. Record identity and style findings separately. For a deliberate difference, explain what it encodes and where the reader learns it. |
| Fits the document | At which widths did you check the render? Name the smallest text or mark you checked, any clipping or wasted space, and what you observed beside the referring paragraph. |
| Reads on a phone | Check the figure in the guide at a portrait phone viewport, such as 390 CSS pixels wide. Record the viewport width and the hardest label or mark to read. Fail if the reader needs to zoom or scroll sideways to read a label or trace a relationship. Prefer portrait layouts. Split side-by-side panels into separate images that stack vertically, using consistent labels and colors across the images. |

## Inventory the labels

List each occurrence of visible text, including legends, headings, and
labels repeated across views. Give each occurrence its own row. A repeated
name can serve a different purpose or be in the wrong place in one view.

| Text | Panel or location | Value | Clarity | Position | Decision |
| --- | --- | --- | --- | --- | --- |
| Exact text | Where it appears | Which passage reference or reading task needs it? What would the reader lose if it were hidden? | Which mark does it name? What keeps it from being read as a nearby mark's label? | Where does it sit relative to that mark? Where does a leader end, and what does it clear? | Keep, move, rewrite, or remove. Record the reason for a change. |

Check the list against the render in every panel. If you have a list of text
objects from the renderer, use it to catch omissions, then inspect the actual
placement in the image. Revisit changed rows on the next render and scan the
full label inventory again for labels that have become redundant.

## Finish the review record

| Check | Answer and observation | Result and any follow-up |
| --- | --- | --- |
| One row per checklist item | Answer the prompt with a finding from the render, the passage, or the fixture. | Record the result and the edit or check that remains. |

For a label check that still feels subjective, ask a reviewer to point to its
target before showing them the intended anchor. For a traversal check, ask them
to trace the arrows and write the visited IDs. When marks nearly touch, inspect
their separation in pixels at the intended display size. Record those
observations with the relevant row. See the [worked radial-cycle review](blender/reviews/radial-cycle.md).

Record the visual review and the automated scene checks separately. The
scene checks cover topology, identities, and geometry. Base the visual
verdict on the weakest applicable finding in each row. Check that each
relationship needed for the reading task is visible in the figure and
explained in the text diagram or prose. Resolve failed checks and pending evidence
before treating the figure as ready for the guide. For render and verification commands, see the
[Blender illustration README](blender/README.md).

SPDX-License-Identifier: CC0-1.0
