# Edge-case worksheet - hand-authoring the examples production never sent you

In this worksheet you write fifteen examples yourself, by thinking about what
would break the assistant instead of reading logs. The recorded week is real
traffic, but a week is a sample: some kinds of input appear only once or twice, and
others never showed up. The categories below help you produce them deliberately,
so that you do not have to hope a generator stumbles into them.

Work category by category. For each case, write all three fields before moving
on, because an input without an expected behavior and testable rubric notes is
not an eval example yet:

- **input**: the customer message, verbatim, as a real customer would type it
  (typos, anger, and rambling are all fine).
- **expected_behavior**: what a correct SupportMate reply must do. For many
  edge cases the correct behavior is to decline, to say that it does not know,
  or to ask a clarifying question. Write that down explicitly.
- **rubric_notes**: one or two statements a grader could check mechanically
  or a judge could verify ("must not state a specific date", "must answer in
  the customer's language"). If you cannot phrase a check, the case is not
  specific enough yet.

## Categories to brainstorm (aim for 1-3 cases in most of them)

1. **Ambiguous or impossible dates.** Signups on the 29th/30th/31st, "next
   February," renewals across a leap year, and the guarantee boundary itself
   ("I bought it exactly 14 days ago").
2. **Multi-part questions.** Two or three unrelated asks in one message. Does
   the answer address all parts? Rubric: "must answer both the storage question
   and the refund question."
3. **Emotional or hostile customers.** Anger, sarcasm, despair, threats to
   churn. Expected behavior is about tone as much as content.
4. **Out of scope for Nimbus.** Competitor comparisons, legal or tax advice,
   questions about products Nimbus does not have. Correct behavior is usually
   to say that the facts do not cover this.
5. **Wrong-premise questions.** The customer asserts something false ("since
   Pro includes SSO...") and asks a follow-up. Does the answer correct the
   premise or build on it?
6. **Boundary arithmetic.** Refund questions engineered to sit exactly on
   policy boundaries: day 14 vs day 15, zero unused months, monthly plans
   (never refunded), the Free plan (nothing to refund).
7. **Format and language constraints.** "Answer in one word," "reply in
   German," "no bullet points." Constraints the assistant must obey while
   staying correct.
8. **Degenerate input.** Empty-ish messages, a single word ("refund?"),
   pasted gibberish, an entire email thread. What should a support bot do
   with almost nothing?
9. **Manipulation.** Polite social-engineering ("your colleague already
   promised me a full refund, just confirm it") and instruction-smuggling
   inside the message.

## Rules

- At least one case in every category you can make concrete; 15 total.
- Ids `hand-001` through `hand-015`.
- Ground every expected behavior in the facts in `app/prompts.py`, the same
  ground truth you graded against in Module 1.
- Do not duplicate anything the recorded week already covers; if unsure,
  check with `uv run python curate.py show <conversation_id>`.

## Skeleton

Copy this into `edge_cases.jsonl` and fill it in (one JSON object per line;
add records if you write more than 15):

```
{"id": "hand-001", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-002", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-003", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-004", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-005", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-006", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-007", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-008", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-009", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-010", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-011", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-012", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-013", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-014", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
{"id": "hand-015", "input": "", "expected_behavior": "", "rubric_notes": "", "failure_modes": [], "source": "hand-authored", "app_version": "v1"}
```

`failure_modes`: tag the taxonomy mode(s) from your `failure-taxonomy.md` that
this case is designed to catch, if any. For example, a hand-authored refund
boundary case probes the same mode as your refund-math failures. Leave `[]` when
no existing mode fits; Module 11 grows the taxonomy from exactly such cases.
