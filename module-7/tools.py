"""SupportMate's two tools, working on the orders in data/refunds/orders.json.

- lookup_order only reads. It returns the facts of an order and leaves the
  policy (is it inside 14 days? how many full unused months?) to the agent.
- issue_refund records the amount it is given. Like many real refund APIs, it
  does not check the policy. It refuses only an unknown order and an order
  that was already refunded.
"""

import json
from datetime import date
from pathlib import Path


def load_state(path: str | Path) -> dict:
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
