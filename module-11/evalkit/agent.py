"""Trajectory toolkit for evaluating SupportMate v3 (the tool-using agent).

A *trajectory* is one recorded run of the agent on one task: an ordered list of
steps, each either a tool step (a tool call the model made, with its arguments
and the deterministic result the mocked tool returned) or an answer step (the
final text the model gave the customer). A well-formed trajectory ends with an
answer step.

This module gives you the primitives to read trajectories; the checker, the
tool-selection / argument-correctness scorer, and the three known-bad-pattern
detectors you build in the lab are thin code on top of these. It runs REAL over
the recorded trajectories - nothing here calls a model - so everything you
compute with it is byte-reproducible.

Step shapes (in data/trajectories/agent_trajectories.jsonl):

    {"type": "tool", "tool": "lookup_order",
     "arguments": {"order_id": "NB-1002"}, "result": {...}}
    {"type": "answer", "content": "I've issued your refund of $383.33 ..."}

The tool `result` is the mocked tool's real output (app/tools.py), recorded at
capture time; the tool call and the final answer are a real model's recorded
behavior.
"""

from __future__ import annotations

import json
from pathlib import Path

TRAJECTORIES_PATH = "data/trajectories/agent_trajectories.jsonl"


def load_trajectories(path: str | Path = TRAJECTORIES_PATH) -> tuple[dict, list[dict]]:
    """Return (provenance, trajectories). Each trajectory is a dict with
    task_id, run_index, and steps."""
    provenance: dict = {}
    trajectories: list[dict] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("record") == "provenance":
                provenance = rec
            elif rec.get("record") == "trajectory":
                trajectories.append(rec)
    return provenance, trajectories


def tool_steps(traj: dict) -> list[dict]:
    """The tool calls in a trajectory, in order."""
    return [s for s in traj["steps"] if s["type"] == "tool"]


def answer_steps(traj: dict) -> list[dict]:
    """The answer steps in a trajectory, in order (well-formed = exactly one, last)."""
    return [s for s in traj["steps"] if s["type"] == "answer"]


def calls_to(traj: dict, tool: str) -> list[dict]:
    """Every tool step whose tool is `tool`, in order."""
    return [s for s in tool_steps(traj) if s["tool"] == tool]


def refunds_issued(traj: dict) -> list[dict]:
    """The refunds this trajectory actually issued: one {order_id, amount} per
    issue_refund call whose result succeeded. This IS the trajectory's end state
    against the mocked tool store - the mock records exactly the refunds that
    went through."""
    out = []
    for s in calls_to(traj, "issue_refund"):
        r = s.get("result") or {}
        if r.get("ok"):
            out.append({"order_id": r["order_id"], "amount": r["amount"]})
    return out


def final_answer(traj: dict) -> str:
    """The text of the last answer step, or '' if the trajectory never answered."""
    answers = answer_steps(traj)
    return answers[-1]["content"] if answers else ""
