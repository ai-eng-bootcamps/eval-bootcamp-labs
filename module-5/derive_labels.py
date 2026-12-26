# derive_labels.py - PROVIDED. Turn per-conversation failure-mode tags into
# per-criterion pass/fail label sets, one per judge.
#
# A judge grades ONE criterion, so its ground truth is per-criterion: a
# conversation is a FAIL example for a criterion iff a human tagged it with that
# criterion's failure mode; every other conversation (clean, or failing on a
# DIFFERENT mode) is a PASS example for this criterion. A tone-tagged
# conversation is a fail for the tone judge and a pass for the hallucination
# judge - the same idea from Module 1, made per-criterion here.
#
# Input: a labels CSV in the annotation_ui schema pinned in Module 1
#   conversation_id,verdict,critique,failure_modes    (failure_modes |-joined)
#
# Ships pointed at data/labels/reference-annotations.csv - a REFERENCE / expert
# label set (Module 3's reference annotation of c001-c100), so every student
# calibrates against identical ground truth and the numbers are reproducible.
# In real practice you calibrate against YOUR OWN Module 1 annotations.csv:
# pass --labels annotations.csv and, if your taxonomy names differ from the
# reference ones, edit CRITERIA below to match your tags. Deriving labels from
# tags is the same either way.
#
#   uv run python derive_labels.py [--labels data/labels/reference-annotations.csv]

import argparse
import csv
import json

# judge criterion -> the failure-mode tag that marks a fail for that criterion.
# These are the reference taxonomy names; your own Module 1 tags may differ.
CRITERIA = {
    "hallucination": "invented-policy",
    "tone": "tone-mismatch",
    "answered": "ignored-constraint",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", default="data/labels/reference-annotations.csv")
    ap.add_argument("--out", default="data/labels/criterion_labels.json")
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.labels, newline="", encoding="utf-8")))
    ids = [r["conversation_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate conversation_id in labels file")

    labels: dict[str, dict[str, str]] = {c: {} for c in CRITERIA}
    for r in rows:
        tags = {t.strip() for t in r["failure_modes"].split("|") if t.strip()}
        failed = r["verdict"].strip().lower() == "fail"
        for crit, mode in CRITERIA.items():
            labels[crit][r["conversation_id"]] = "fail" if (failed and mode in tags) else "pass"

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(labels, f, indent=2)
        f.write("\n")

    print(f"derived per-criterion labels for {len(rows)} conversations "
          f"from {args.labels}\n")
    print(f"{'criterion':<16}{'fail':>6}{'pass':>6}   ground-truth fail ids")
    for crit, mode in CRITERIA.items():
        fails = sorted(k for k, v in labels[crit].items() if v == "fail")
        print(f"{crit + ' (' + mode + ')':<16}"
              f"{len(fails):>6}{len(rows) - len(fails):>6}   {', '.join(fails)}")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
