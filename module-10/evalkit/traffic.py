"""The evalkit traffic player.

Two modes over the same recorded conversation pack (see the pack's
provenance record: real model output; token counts estimated, latency and
timestamps simulated):

- materialize (default, Module 1's behavior): deterministically turn the
  pack into per-day JSONL log files - the logs SupportMate would have
  written in production. No model calls, no servers.

      uv run python -m evalkit.traffic [--pack ...] [--logs logs]

- stream (new in Module 2): replay the same week of traffic THROUGH the
  running app, one HTTP request per recorded turn, in timestamp order.
  Multi-turn conversations send the running history exactly as a real
  client would. The app answers from the replay server, so the responses
  are the same recorded completions - but now every request travels the
  real request path, which is what tracing instruments.

      uv run python -m evalkit.traffic --stream [--app http://127.0.0.1:8000]

Streaming also attaches a user id to every request, so traces can be
attributed to users. The corpus records no real users, so these ids are
SIMULATED attribution metadata: a deterministic function of the
conversation id (same for every student), labeled as simulated wherever
they are used.
"""

import argparse
import hashlib
import json
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path


def user_for(conversation_id: str) -> str:
    """SIMULATED user attribution: deterministically map a conversation to one
    of 60 stable pseudo-customers. The corpus has no real user identities."""
    n = int(hashlib.sha256(conversation_id.encode("utf-8")).hexdigest(), 16) % 60
    return f"customer-{n + 1:03d}"


def load_conversations(pack_path: Path) -> tuple[dict, list[dict]]:
    """Read ONE pack file; return (provenance, per-conversation turn lists).

    Reads the named pack directly rather than the whole fixtures directory: a lab
    dir may hold several packs (traffic + recorded judge verdicts), and the player
    streams only the pack it was given."""
    provenance: dict = {}
    by_conv: dict[str, list[dict]] = defaultdict(list)
    with open(pack_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("record") == "provenance":
                provenance = rec
            elif rec.get("record") == "completion":
                by_conv[rec["key"]["conversation_id"]].append(rec)

    conversations = []
    for conv_id in sorted(by_conv):
        turns = sorted(by_conv[conv_id], key=lambda r: r["key"]["turn"])
        conversations.append({
            "conversation_id": conv_id,
            "turns": turns,
            "ts": turns[0]["ts"],
        })
    conversations.sort(key=lambda c: (c["ts"], c["conversation_id"]))
    return provenance, conversations


def materialize(provenance: dict, conversations: list[dict], logs_dir: Path) -> None:
    """Module 1's mode: write the pack as per-day JSONL log files."""
    logs = []
    for conv in conversations:
        turns = conv["turns"]
        logs.append({
            "conversation_id": conv["conversation_id"],
            "turns": [{"user": t["user"], "assistant": t["completion"]} for t in turns],
            "model": provenance["model"],
            "tokens": {
                "input": sum(t["usage"]["input_tokens"] for t in turns),
                "output": sum(t["usage"]["output_tokens"] for t in turns),
            },
            "latency_ms": sum(t["latency_ms"] for t in turns),
            "ts": turns[0]["ts"],
        })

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


def stream(conversations: list[dict], app_url: str) -> None:
    """Module 2's mode: send every recorded turn through the running app."""
    health = _get(f"{app_url}/health")
    print(f"app: SupportMate {health['app_version']} at {app_url} (mode: {health['mode']})")

    sent_turns = 0
    for i, conv in enumerate(conversations, start=1):
        conv_id = conv["conversation_id"]
        history: list[dict] = []
        for rec in conv["turns"]:
            reply = _post(f"{app_url}/chat", {
                "question": rec["user"],
                "conversation_id": conv_id,
                "turn": rec["key"]["turn"],
                "run_index": rec["key"]["run_index"],
                "history": history,
                "user_id": user_for(conv_id),
            })
            history.append({"user": rec["user"], "assistant": reply["answer"]})
            sent_turns += 1
        if i % 50 == 0:
            print(f"  streamed {i}/{len(conversations)} conversations ({sent_turns} requests)")

    print(f"{len(conversations)} conversations ({sent_turns} requests) streamed through {app_url}")


def stream_v3(conversations: list[dict], app_url: str) -> None:
    """v3 mode (Module 8): the recorded pack holds one model-turn completion per
    AGENT-LOOP step, not per customer turn. So send ONE request per conversation -
    the customer's opening question - and let the v3 app run the tool loop itself,
    resolving each model turn against the replay server by key. One conversation =
    one trace (the whole trajectory), which is what the online scorer samples."""
    health = _get(f"{app_url}/health")
    print(f"app: SupportMate {health['app_version']} at {app_url} (mode: {health['mode']})")
    for i, conv in enumerate(conversations, start=1):
        conv_id = conv["conversation_id"]
        first = conv["turns"][0]
        _post(f"{app_url}/chat", {
            "question": first["user"],
            "conversation_id": conv_id,
            "run_index": first["key"]["run_index"],
            "user_id": user_for(conv_id),
        })
        if i % 10 == 0:
            print(f"  streamed {i}/{len(conversations)} conversations")
    print(f"{len(conversations)} conversations streamed through {app_url}")


def _get(url: str) -> dict:
    with urllib.request.urlopen(url) as resp:
        return json.load(resp)


def _post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise SystemExit(
            f"app returned HTTP {e.code} for {payload['conversation_id']} "
            f"turn {payload.get('turn', 1)}: {detail}"
        ) from None


def main():
    parser = argparse.ArgumentParser(description="evalkit traffic player")
    parser.add_argument("--pack", default="data/fixtures/m1_traffic_sonnet.jsonl")
    parser.add_argument("--stream", action="store_true",
                        help="stream the pack through the running app instead of writing log files")
    parser.add_argument("--app", default="http://127.0.0.1:8000", help="app URL (stream mode)")
    parser.add_argument("--logs", default="logs", help="output directory (materialize mode)")
    args = parser.parse_args()

    pack_path = Path(args.pack)
    provenance, conversations = load_conversations(pack_path)
    mode = "streaming recorded conversations through the app" if args.stream \
        else "materializing recorded conversations (no model calls)"
    print(f"traffic player: {mode}")
    print(f"  source: {pack_path}")
    print(f"  model:  {provenance['model']}, captured {provenance['captured']} "
          f"({provenance['note']})")

    if args.stream:
        print("  users:  simulated attribution - deterministic pseudo-customer ids; "
              "the corpus has no real users")
        if provenance.get("app_version") == "v3":
            # v3 packs hold one completion per AGENT-LOOP step: send one request
            # per conversation and let the app run the loop (see stream_v3).
            stream_v3(conversations, args.app.rstrip("/"))
        else:
            stream(conversations, args.app.rstrip("/"))
    else:
        materialize(provenance, conversations, Path(args.logs))


if __name__ == "__main__":
    main()
