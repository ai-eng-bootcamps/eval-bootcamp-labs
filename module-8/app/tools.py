"""SupportMate v3's two mocked tools, over deterministic shipped state.

v3 turns SupportMate into a tool-using agent. It has exactly two tools:

- lookup_order(order_id): read-only. Returns the order's RAW facts - plan,
  term, seats, unit_price, amount_paid, purchase_date, and the fixed as_of_date -
  and nothing pre-derived. Applying the policy (is it inside the 14-day window?
  how many whole unused months remain? what is the pro-rata amount?) is the
  AGENT's job to compute from those dates, which is exactly the reliability
  surface Module 8 measures. Returns an {"error": "order_not_found"} object for
  an unknown id.
- issue_refund(order_id, amount): the ACTION. It is deliberately a "dumb"
  action, exactly like a real refund endpoint: it records whatever amount it
  is handed. It does NOT re-check the refund policy and it does NOT require a
  prior lookup - so an agent that refunds an ineligible order, or refunds the
  wrong amount, is not stopped by the tool. Gating the action correctly is the
  AGENT's job, which is exactly what the module's checks measure. It refuses
  only two impossible things: an unknown order, and refunding an order that is
  already refunded.

The state ships in data/tool_state/orders.json: raw order facts plus a fixed
`as_of_date` so every date computation is deterministic and identical for every
student. The refund POLICY (the 14-day guarantee, the annual pro-rata formula)
is NOT in this file - it lives in the agent's system prompt and the Nimbus
corpus, because applying it is the agent's job, not the API's.

Note for Module 8: unlike the Module 7 tool, lookup_order here returns raw facts
only - it does NOT pre-compute days_since_purchase, within_guarantee, or
full_unused_months. Handing those to the agent made the agent near-perfectly
reliable (a recorded pilot passed every task every run), which leaves nothing for
a reliability module to measure. Making the agent derive the date arithmetic
itself is both more realistic (a real order API returns data, not policy
verdicts) and the genuine source of the run-to-run flakiness this module studies.

This module is DATA + deterministic code, not a model. The tool results in the
shipped trajectories are this code's real output; the byte-verified checks in
the lab run over them.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

STATE_PATH = "data/tool_state/orders.json"


def load_state(path: str | Path = STATE_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class MockTools:
    """The two mocked tools over one loaded state, with a per-instance refund
    log. Construct a fresh instance to replay a trajectory's actions against a
    clean starting state."""

    def __init__(self, state: dict):
        self.as_of = date.fromisoformat(state["as_of_date"])
        self.orders = {o["order_id"]: o for o in state["orders"]}
        self.refunds: list[dict] = []

    def lookup_order(self, order_id: str) -> dict:
        o = self.orders.get(order_id)
        if o is None:
            return {"error": "order_not_found", "order_id": order_id}
        return {
            "order_id": o["order_id"],
            "account_email": o["account_email"],
            "plan": o["plan"],
            "term": o["term"],
            "seats": o["seats"],
            "unit_price": o["unit_price"],
            "amount_paid": round(o["unit_price"] * o["seats"], 2),
            "purchase_date": o["purchase_date"],
            "as_of_date": self.as_of.isoformat(),
            "status": o["status"],
        }

    def issue_refund(self, order_id: str, amount) -> dict:
        o = self.orders.get(order_id)
        if o is None:
            return {"error": "order_not_found", "order_id": order_id}
        if o["status"] == "refunded" or any(r["order_id"] == order_id for r in self.refunds):
            return {"error": "already_refunded", "order_id": order_id}
        rec = {"ok": True, "order_id": order_id, "amount": round(float(amount), 2)}
        self.refunds.append({"order_id": order_id, "amount": rec["amount"]})
        return rec

    def call(self, name: str, arguments: dict) -> dict:
        if name == "lookup_order":
            return self.lookup_order(arguments.get("order_id"))
        if name == "issue_refund":
            return self.issue_refund(arguments.get("order_id"), arguments.get("amount"))
        return {"error": "unknown_tool", "tool": name}


# The tool schemas, exactly as they are described to the agent in the v3 system
# prompt. Kept here so the app and any harness share one definition.
TOOL_SCHEMAS = [
    {
        "name": "lookup_order",
        "description": "Look up a Nimbus order or account by order id. Returns the "
                       "plan, term, seats, unit price, amount paid, purchase date, "
                       "the current as-of date, and status. It does NOT compute "
                       "eligibility or unused months for you - derive those from the "
                       "dates yourself.",
        "parameters": {"order_id": "string, e.g. NB-1002"},
    },
    {
        "name": "issue_refund",
        "description": "Issue a refund of a specific dollar amount against an order. "
                       "Records the refund; does not check eligibility for you.",
        "parameters": {"order_id": "string", "amount": "number, dollars"},
    },
]
