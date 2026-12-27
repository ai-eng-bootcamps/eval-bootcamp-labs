"""Load the recorded conversations. Every script in this lab starts here."""

import json
from pathlib import Path

SUPPORT_DESK = Path("data/support-desk")
REFUNDS = Path("data/refunds")
MODELS = ["sonnet", "haiku", "gemini"]

# The tools that change something, with the arguments that matter. Tools that
# only read (lookup_order, find_account, ...) are not listed.
CHANGES = {
    "issue_refund": ["amount"],
    "charge_card": ["amount"],
    "add_credit": ["amount"],
    "cancel_subscription": [],
    "set_seats": ["seats"],
    "change_plan": ["plan", "effective"],
    "set_auto_renew": ["on"],
    "escalate_to_human": [],
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_lines(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


def tool_turn(name, args, result):
    """One tool call. `action` is what it would change, such as ("issue_refund",
    "NB-2001", 939.17), or None for a tool that only reads."""
    args = args if isinstance(args, dict) else {}
    action = None
    if name in CHANGES:
        target = args.get("order_id") or args.get("subscription_id") or args.get("account_id")
        action = (name, target, *[args.get(key) for key in CHANGES[name]])
    ok = isinstance(result, dict) and result.get("ok") is True
    return {"who": "tool", "name": name, "args": args, "result": result, "action": action, "ok": ok}


def load_conversation(path):
    """One support-desk conversation as a list of turns."""
    turns = []
    for line in read_lines(path):
        if line["who"] == "tool":
            turns.append(tool_turn(line["name"], line["args"], line["result"]))
        else:
            turns.append({"who": line["who"], "text": line["text"]})
    return turns


def load_pass(path):
    """One pass over the 16 refund requests: {request id: turns}."""
    messages = {r["id"]: r["message"] for r in read_lines(REFUNDS / "requests.jsonl")}
    requests = {rid: [{"who": "customer", "text": text}] for rid, text in messages.items()}
    for line in read_lines(path):
        turn = line["turn"]
        if "answer" in turn:
            step = {"who": "agent", "text": str(turn["answer"])}
        elif "tool" in turn:
            step = tool_turn(turn["tool"], turn.get("arguments"), line["result"])
        else:
            step = {"who": "invalid", "text": turn["invalid"]}
        requests[line["cid"]].append(step)
    return requests


def load_passes(model):
    """The three recorded passes of one model."""
    return [load_pass(REFUNDS / "runs" / f"{model}-{n}.jsonl") for n in (1, 2, 3)]


def reply_of(turns):
    """The agent's last message, or "" if it never sent one."""
    texts = [turn["text"] for turn in turns if turn["who"] == "agent"]
    return texts[-1] if texts else ""


def describe(actions):
    """Actions as short text for printing."""
    return ", ".join(" ".join(str(part) for part in action) for action in actions) or "no change"
