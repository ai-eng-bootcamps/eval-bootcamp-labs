"""The Module 1 annotation UI: a small local web app for open-coding logged
conversations - pass/fail verdict + a one-sentence critique + failure-mode
tags, captured PER CONVERSATION.

It reads the JSONL log files written by the traffic player and maintains
annotations.csv. Modules 8 and 10 reuse this UI for their review passes.

THE CSV SCHEMA IS A COURSE CONTRACT - DO NOT CHANGE IT.
Module 5's judge-calibration lab reads this schema as per-criterion human
ground truth, from a shipped reference file by default or from yours (a
conversation tagged with a failure mode is a "fail" example for that mode's
judge). The schema:

    conversation_id,verdict,critique,failure_modes

    - conversation_id  the logged conversation id (e.g. c042)
    - verdict          pass | fail
    - critique         free text; required for every fail
    - failure_modes    zero or more tags joined by "|" (e.g. tag-a|tag-b);
                       typically empty during open coding and back-filled
                       after you build your taxonomy

Rows are sorted by conversation_id; the whole file is rewritten atomically on
every save, so it is always valid CSV and safe to open mid-session.

Run it from the lab root:

    uv run python -m annotation_ui.app [--logs logs] [--out annotations.csv] [--port 8100]
"""

import argparse
import csv
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

CSV_FIELDS = ["conversation_id", "verdict", "critique", "failure_modes"]
UI_DIR = Path(__file__).parent

app = FastAPI(title="annotation-ui")
state: dict = {"logs": [], "by_id": {}, "annotations": {}, "out": Path("annotations.csv")}


def load_logs(logs_dir: Path) -> list[dict]:
    records = []
    for path in sorted(logs_dir.glob("*.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if rec.get("record") == "provenance":
                    continue
                records.append(rec)
    records.sort(key=lambda r: (r["ts"], r["conversation_id"]))
    return records


def load_annotations(out: Path) -> dict[str, dict]:
    annotations = {}
    if out.exists():
        with open(out, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                annotations[row["conversation_id"]] = {
                    "verdict": row["verdict"],
                    "critique": row["critique"],
                    "failure_modes": [t for t in row["failure_modes"].split("|") if t],
                }
    return annotations


def write_annotations() -> None:
    """Rewrite the CSV (schema above) atomically, rows sorted by conversation_id."""
    out: Path = state["out"]
    tmp = out.with_name(out.name + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for conv_id in sorted(state["annotations"]):
            a = state["annotations"][conv_id]
            writer.writerow({
                "conversation_id": conv_id,
                "verdict": a["verdict"],
                "critique": a["critique"],
                "failure_modes": "|".join(a["failure_modes"]),
            })
    os.replace(tmp, out)


class Annotation(BaseModel):
    conversation_id: str
    verdict: str
    critique: str = ""
    failure_modes: list[str] = []


@app.get("/", response_class=HTMLResponse)
def index():
    return (UI_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/api/summary")
def summary():
    return {"conversations": len(state["logs"]), "annotated": len(state["annotations"])}


@app.get("/api/conversations")
def conversations():
    return [
        {
            "conversation_id": rec["conversation_id"],
            "ts": rec["ts"],
            "turns": len(rec["turns"]),
            "annotation": state["annotations"].get(rec["conversation_id"]),
        }
        for rec in state["logs"]
    ]


@app.get("/api/conversation/{conv_id}")
def conversation(conv_id: str):
    rec = state["by_id"].get(conv_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"no logged conversation {conv_id!r}")
    return {**rec, "annotation": state["annotations"].get(conv_id)}


@app.get("/api/tags")
def tags():
    return sorted({t for a in state["annotations"].values() for t in a["failure_modes"]})


@app.post("/api/annotate")
def annotate(a: Annotation):
    if a.conversation_id not in state["by_id"]:
        raise HTTPException(status_code=404, detail=f"no logged conversation {a.conversation_id!r}")
    if a.verdict not in ("pass", "fail"):
        raise HTTPException(status_code=400, detail="verdict must be 'pass' or 'fail'")
    if a.verdict == "fail" and not a.critique.strip():
        raise HTTPException(status_code=400, detail="a fail needs a critique - what is wrong?")
    modes = [t.strip() for t in a.failure_modes if t.strip()]
    if any("|" in t or "," in t for t in modes):
        raise HTTPException(status_code=400, detail="tags may not contain '|' or ','")
    state["annotations"][a.conversation_id] = {
        "verdict": a.verdict,
        "critique": a.critique.strip(),
        "failure_modes": modes,
    }
    write_annotations()
    return {"saved": a.conversation_id, "annotated": len(state["annotations"])}


def main():
    parser = argparse.ArgumentParser(description="Module 1 annotation UI")
    parser.add_argument("--logs", default="logs", help="directory of JSONL log files")
    parser.add_argument("--out", default="annotations.csv", help="annotation CSV path")
    parser.add_argument("--port", type=int, default=8100)
    args = parser.parse_args()

    state["logs"] = load_logs(Path(args.logs))
    state["by_id"] = {rec["conversation_id"]: rec for rec in state["logs"]}
    state["out"] = Path(args.out)
    state["annotations"] = load_annotations(state["out"])

    import uvicorn

    print(f"annotation UI on http://127.0.0.1:{args.port} "
          f"({len(state['logs'])} conversations from {args.logs}/, "
          f"annotations -> {args.out})", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
