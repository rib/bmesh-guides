# Writing the radial mesh guides

Write as a mesh kernel maintainer explaining an operation to a colleague
who will implement it in another codebase. Assume the reader knows basic
mesh topology. Give them enough detail to predict how the mesh changes
and check their implementation.

Lead with the definition, rule, or change to the mesh. Name the affected
elements, the condition, and the result. Give exact traversal order,
comparisons, tolerances, and fallbacks where they affect behavior. Follow
the rule with the reason or a worked example when the reader needs it.

The goal is to write clear and concise technical guidance. Use plain verbs,
one name per concept.

## Rules

1. No fluff: Remove empty throat-clearing introductions (e.g.,
  "In today's fast-paced world," "When it comes to") and generic wrap-up summaries
  ("In conclusion," "Overall," "By following these steps"). Start with the core
  point and stop when you're done.
2. No AI buzzwords: Do not use overused AI vocabulary, including: delve, tapestry,
   testament, realm, landscape, game-changer, unleash, elevate, foster, pivotal,
   crucial, intricate, underscore, beacon, nuanced, streamline, robust, harness,
   navigating, embarking, or ever-evolving.
3. Fix the rhythm: Vary your sentence length. Mix short, punchy sentences with
   longer ones. Avoid repetitive sentence structures, especially the
   "Not only X, but also Y" or "Whether you're X or Y" formulas.
4. Use plain, direct language: Replace corporate jargon and puffed-up verbs with
   everyday words (e.g., use "use" instead of "utilize," "show" instead of
   "showcase," "help" instead of "facilitate").
5. Be concrete: Replace vague, sweeping statements with specific, grounded phrasing.
   Keep the original meaning and facts intact, but make the tone natural,
   technical, and direct.
6. Tone check: Make it sound like a senior engineer.

## Patterns to remove

1. **Announcing importance.** Cut phrases such as `load-bearing` and
   `a subtle but important consequence`. Give the dependency directly.
   “Tag holes before classifying the remaining input hull edges” tells the
   reader what to do. [Convex hull](operators/CONVEX_HULL.md#4-classifying-input-elements)
2. **Staged objections and rhetorical questions.** Drop headings such as
   `The trap` and `Is it reproducible? Yes`. Cut openings that refute an
   imagined misconception. A face split reuses the perimeter loops and
   preserves the perimeter edges’ radial entries.
   [Cycle traversal](RADIAL_EDGE_STRUCTURE.md#6-cycle-traversal)
3. **Invented shorthand and metaphors.** Replace `entry-motion discriminant`
   with “when the radial entry changes” and `the parity gate correctly reddens`
   with “the parity test fails”. Use the same term each time a reader needs to
   recognize a field, element, or operation.
4. **Repeating the same rule.** Keep a single explanation of a condition such
   as extrude’s deletion test. Use the example to show a distinct result.
   With `use_keep_orig` clear, one neighboring face outside the input can
   trigger deletion of every input face. Link back to the rule from later
   sections. [Extrude region](operators/EXTRUDE.md)
5. **Stacked emphasis and asides.** Split sentences that carry several
   parenthetical notes or em-dash interruptions. Use backticks for identifiers.
   Remove bold and italics that only supply stress. Give each list item a
   distinct case, step, or result.
6. **Draft history in the explanation.** Cut references to what “earlier
   drafts” missed or what is “now pinned”. State the verified rule and cite a
   fixture when it helps the reader reproduce an edge case. [Bevel](operators/BEVEL.md)

## Images

Use the [illustration review checklist](ILLUSTRATION_REVIEW.md) when adding or
revising figures in these guides.

## Background reading

[Wikipedia’s style notes](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) ·
[Claude-isms thread](https://www.reddit.com/r/ClaudeAI/comments/1v33cab/favorite_claudeisms_in_no_particular_order/) ·
[AI-isms catalogue](https://app-knowledgebase-assets.s3.us-west-2.amazonaws.com/files/125033be-c126-45db-942e-8457541c4598-ai-isms-bible.json)
