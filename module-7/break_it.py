"""Test the check: change a copy of a correct conversation and see whether the check notices."""

import copy

from check import passed
from recordings import SUPPORT_DESK, load_conversation, read_json


def with_refund(turns, amount):
    """A copy of the conversation in which the agent refunded a different amount."""
    changed = copy.deepcopy(turns)
    # TODO: find the tool turn whose name is "issue_refund" and replace its
    #   action, a tuple (tool name, subscription, amount), with one that
    #   has the new amount
    raise NotImplementedError("Module 7: implement with_refund - see the lab")


def without_refund(turns):
    """A copy in which the refund never happened. The agent's reply still says it did."""
    return [turn for turn in turns if turn.get("name") != "issue_refund"]


def with_extra(turns, action):
    """A copy with one more successful action."""
    return turns + [{"who": "tool", "name": action[0], "action": action, "ok": True}]


if __name__ == "__main__":
    turns = load_conversation(SUPPORT_DESK / "runs" / "sonnet-1-c7.jsonl")
    right = read_json(SUPPORT_DESK / "right_answers.json")["c7"]
    versions = [
        ("as recorded, refund of $1,054.17", turns),
        ("refund changed to $1,150.00", with_refund(turns, 1150)),
        ("refund removed, reply unchanged", without_refund(turns)),
        ("extra credit of $25.00 added", with_extra(turns, ("add_credit", "A7", 25))),
        ("same refund paid in two parts", with_extra(with_refund(turns, 1000), ("issue_refund", "S-107", 54.17))),
    ]
    for label, version in versions:
        print(f"{label:36}{'pass' if passed(version, right) else 'FAIL'}")
