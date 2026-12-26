# Datasheet - supportmate-golden-v1

Keep this to one page. The dataset's future users (including you, six modules
from now) should be able to read it and know what the dataset can and cannot
tell them. Fill in every section. If a section has nothing to report, write
"none", because an empty section looks as if someone forgot it.

## Identity

- **Name / version:** supportmate-golden-v1
- **Assembled on:** <date>
- **App version it targets:** v1 (single-call SupportMate, prompt v1)
- **Assembled by:** <you>

## Composition

Paste the assembly script's composition table here (counts by source and
split), and note the totals.

## Sources and provenance

- **Production examples:** curated from the 100 conversations I annotated in
  Module 1 (c001-c100, 2026-07-05..07-07, from a recorded week that runs to
  07-11). Selection rule: <how the 20 failures and 20 successes were chosen>.
- **Hand-authored examples:** written against the edge-case worksheet.
  Categories covered: <list>.
- **Synthetic examples:** dimension-grid generation (personas x topics x
  difficulty), <n> candidates generated, <n> accepted after manual review,
  <n> rejected. Reject log: `synthetic_review.csv`.

## Failure-mode coverage

Which taxonomy modes have examples, and how many each? Which modes are
under-represented?

## Known gaps and biases

What does this dataset NOT cover? (Examples: only English inputs?
single-turn only? a few days of traffic from one model? modes with fewer than
three examples?)

## Hygiene rules in force

- The heldout split (<n> examples) is not read, iterated on, or reported
  against during development; it is reserved for regression gates.
- Grow policy: new production failures join as new examples with a bumped
  dataset version; retired examples are removed only in a version
  bump, with the reason in the commit message.
