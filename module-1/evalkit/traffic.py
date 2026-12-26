"""The evalkit traffic player: materializes a recorded conversation pack as
local JSONL log files - the logs SupportMate would have written in production.

No model calls, no servers: the pack in data/fixtures/ is a recording of real
model traffic (see its provenance record), and this tool deterministically
turns it into per-day log files, byte-identical for every student.

Log format (the Module 1 pre-tracing contract; Module 2 replaces it with real
tracing): one JSON record per conversation:

    {"conversation_id", "turns": [{"user", "assistant"}, ...],
     "model", "tokens": {"input", "output"}, "latency_ms", "ts"}

tokens and latency_ms are conversation totals copied from the pack; per the
pack's provenance, token counts are estimates computed from the recorded text
and latency values are simulated. Later modules extend this player to stream
recorded traffic against a live app; Module 1 only materializes logs.

Run it from the lab root:

    uv run python -m evalkit.traffic [--pack data/fixtures/m1_traffic_sonnet.jsonl] [--logs logs]
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from evalkit.store import FixtureStore


def load_conversations(pack_path: Path) -> tuple[dict, list[dict]]:
    """Read one pack file; return (provenance, conversation log records)."""
    store = FixtureStore(pack_path.parent)
    provenance = store.provenance[pack_path.name]
    by_conv: dict[str, list[dict]] = defaultdict(list)
    for rec in store.records.values():
        by_conv[rec["key"]["conversation_id"]].append(rec)

    logs = []
    for conv_id in sorted(by_conv):
        turns = sorted(by_conv[conv_id], key=lambda r: r["key"]["turn"])
        logs.append({
            "conversation_id": conv_id,
            "turns": [{"user": t["user"], "assistant": t["completion"]} for t in turns],
            "model": provenance["model"],
            "tokens": {
                "input": sum(t["usage"]["input_tokens"] for t in turns),
                "output": sum(t["usage"]["output_tokens"] for t in turns),
            },
            "latency_ms": sum(t["latency_ms"] for t in turns),
            "ts": turns[0]["ts"],
        })
    logs.sort(key=lambda r: (r["ts"], r["conversation_id"]))
    return provenance, logs


def main():
    parser = argparse.ArgumentParser(description="evalkit traffic player (materialize mode)")
    parser.add_argument("--pack", default="data/fixtures/m1_traffic_sonnet.jsonl")
    parser.add_argument("--logs", default="logs", help="output directory for the log files")
    args = parser.parse_args()

    pack_path = Path(args.pack)
    provenance, logs = load_conversations(pack_path)
    print("traffic player: materializing recorded conversations (no model calls)")
    print(f"  source: {pack_path}")
    print(f"  model:  {provenance['model']}, captured {provenance['captured']} "
          f"({provenance['note']})")

    logs_dir = Path(args.logs)
    logs_dir.mkdir(parents=True, exist_ok=True)
    by_day: dict[str, list[dict]] = defaultdict(list)
    for rec in logs:
        by_day[rec["ts"][:10]].append(rec)
    for day in sorted(by_day):
        path = logs_dir / f"supportmate-{day}.jsonl"
        with open(path, "w", encoding="utf-8") as f:
            for rec in by_day[day]:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"wrote {path}  ({len(by_day[day])} conversations)")

    total_turns = sum(len(rec["turns"]) for rec in logs)
    print(f"{len(logs)} conversations ({total_turns} turns) materialized into {logs_dir}/")


if __name__ == "__main__":
    main()
