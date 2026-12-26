"""The pinned golden-dataset schema - a course contract from Module 3 on.

Every eval dataset in this course is JSONL, one example per line, with
exactly these fields:

    id                unique string (e.g. "prod-c021", "hand-003",
                      "syn-freelancer-pricing-simple")
    input             the customer message the app will be asked to answer
    expected_behavior what a correct answer must do - prose, owned by a human
    rubric_notes      testable statements a grader or judge can check
                      (raw material for Module 5's judge rubrics)
    failure_modes     list of taxonomy tags this example probes ([] if none)
    source            one of: production | hand-authored | synthetic
    split             one of: dev | heldout (assigned at assembly; absent in
                      the intermediate per-source files)
    app_version       the app version the example was written against

Modules 4, 6, 10, and 11 consume datasets in this exact format. The validator
fails loudly on the first malformed example rather than letting it rot
silently inside a metric.
"""

from __future__ import annotations

import json
from pathlib import Path

FIELDS = ("id", "input", "expected_behavior", "rubric_notes",
          "failure_modes", "source", "split", "app_version")
TEXT_FIELDS = ("id", "input", "expected_behavior", "rubric_notes", "app_version")
SOURCES = ("production", "hand-authored", "synthetic")
SPLITS = ("dev", "heldout")


def validate_record(rec: dict, where: str = "record", *, require_split: bool = True) -> None:
    """Raise ValueError with a precise message if `rec` violates the schema."""
    if not isinstance(rec, dict):
        raise ValueError(f"{where}: not a JSON object")
    expected = set(FIELDS) if require_split else set(FIELDS) - {"split"}
    unknown = set(rec) - set(FIELDS)
    if unknown:
        raise ValueError(f"{where}: unknown field(s) {sorted(unknown)}")
    missing = expected - set(rec)
    if missing:
        raise ValueError(f"{where}: missing field(s) {sorted(missing)}")
    for field in TEXT_FIELDS:
        if field in rec and (not isinstance(rec[field], str) or not rec[field].strip()):
            raise ValueError(f"{where}: {field} must be a non-empty string")
    modes = rec["failure_modes"]
    if not isinstance(modes, list) or any(not isinstance(m, str) or not m.strip() for m in modes):
        raise ValueError(f"{where}: failure_modes must be a list of non-empty strings")
    if rec["source"] not in SOURCES:
        raise ValueError(f"{where}: source must be one of {list(SOURCES)}, got {rec['source']!r}")
    if "split" in rec and rec["split"] not in SPLITS:
        raise ValueError(f"{where}: split must be one of {list(SPLITS)}, got {rec['split']!r}")


def load_dataset(path: str | Path, *, require_split: bool = True) -> list[dict]:
    """Load and validate one dataset (or intermediate per-source) JSONL file."""
    path = Path(path)
    records: list[dict] = []
    seen: set[str] = set()
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            where = f"{path.name} line {n}" + (f" ({rec['id']})" if isinstance(rec, dict) and rec.get("id") else "")
            validate_record(rec, where, require_split=require_split)
            if rec["id"] in seen:
                raise ValueError(f"{where}: duplicate id {rec['id']!r}")
            seen.add(rec["id"])
            records.append(rec)
    return records
