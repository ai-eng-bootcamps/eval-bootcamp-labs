# Module 4 findings - code graders over the SupportMate grid

Fill this in after the grid run (Part 3), the custom metrics (Part 4b), and
the reading pass (Part 5). It is the module's main deliverable, and its last
section is the brief for Module 5.

## 1. The matrix

Paste the `summarize_grid.py` output and the pytest failure summary here.

```
(paste)
```

## 2. What the failures say

For each failed assertion and each failed metric test, record which (model,
prompt version) cell it is in, which example, and what actually went wrong in
the text. Run `uv run python show.py <id>` and read the reply before you write:
the grader's reason string tells you where to look, and the finding is what you
see there.

| cell | example | check | what the output actually did |
|---|---|---|---|
|  |  |  |  |

## 3. Winner - for the code-gradable properties only

Which (model, prompt version) would you ship based on this grid alone, and what
does that verdict cover? Name at least one part of quality that the grid tells
you nothing about.

## 4. Which taxonomy failure modes did code grade - and which did it not?

Go through your Module 1 taxonomy (or the reference tags: invented-policy,
date-mishandling, refund-math, tone-mismatch, ignored-constraint). For each
mode, say whether it is fully code-gradable, partially (which slice?), or not at
all. Cite at least two concrete outputs that the grid scored as passing and that
you would fail after reading them. Suggested reading, comparing the four cells
each time: `uv run python show.py hand-015`, `uv run python show.py prod-c025`,
`uv run python show.py hand-006`.

## 5. The brief for Module 5

One paragraph: what would an automated grader need to be able to do to catch
the failures in section 4, and what would it take for you to trust such a
grader's verdicts?
