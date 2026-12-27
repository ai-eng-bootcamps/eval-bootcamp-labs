# SupportMate Evals Runbook (template)

> Part C of the capstone. Fill every section as if you are onboarding a teammate
> who will keep the loop running after you leave. Copy this file to `runbook.md`
> and complete it. It is graded on completeness and correctness of the process
> you describe, not on any score. Delete these italic prompts as you go.

## 1. Architecture

*Diagram the closed loop (ASCII is fine): traffic -> traces -> online scores ->
flagged failures -> human review -> new eval cases -> regression check ->
CI gate -> safer changes.
Name the component that owns each arrow (app/tracing, scorer worker, threshold
alert, annotation UI, golden dataset, regression check, CI gate + canary).*

## 2. What is measured, and where

*For each instrument, one line: what it checks, online vs offline, and where the
result lands.*

- Inline guardrails (input/output): ...
- Online scorer worker (which judge, sample rate, target): ...
- Latency SLO (p95 threshold): ...
- Regression check on the promoted cases (which cases, pass rule): ...
- CI eval gate (which split, which graders/judge, block rule): ...
- Canary (per-variant score, rollback rule): ...

## 3. Alert meanings and first response

*For each alert, what it means and the first thing the on-call person should do.*

- Quality alert (groundedness interval's upper bound < target): ...
- Latency SLO alert (p95 > threshold): ...
- Canary rollback fired: ...

## 4. Judge calibration status

*Which judges exist, when each was last calibrated, its last measured TPR/TNR,
and the cadence for re-calibration against accumulating human labels.*

## 5. The change checklist

*The sequence every prompt/model/retrieval change goes through before it reaches
all traffic. (Regression check on the promoted cases -> offline gate on
held-out -> shadow -> canary with rollback rule -> post-rollout score watch.)*

## 6. The weekly ritual

*The recurring human work that keeps the loop running: who reads traces (flagged
AND a sample of unflagged), who reviews the flagged-failure queue and graduates
cases, who watches dataset composition, and who owns re-calibration.*

## 7. Dataset composition

*Current failure-mode mix of the golden dataset, and the plan for keeping it
representative (curate under-represented modes; do not only harvest what the
online judge flags). Then list each case you captured in Part B: input, expected
behavior, rubric notes and failure mode.*
