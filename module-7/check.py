"""Compare what the agent did with the right answer for each conversation.

    uv run python check.py                               the 20 support-desk conversations
    uv run python check.py data/refunds/runs/haiku-1.jsonl   one pass over the 16 refund requests
"""

import sys

from recordings import REFUNDS, SUPPORT_DESK, describe, load_conversation, load_pass, read_json

MONEY = {"issue_refund", "charge_card", "add_credit"}


def actions_done(turns):
    """The changes the agent really made, in order."""
    # TODO: go through the turns and keep turn["action"] when
    #   - the turn is a tool call (turn["who"] == "tool"),
    #   - the tool changes something (turn["action"] is not None), and
    #   - the call succeeded (turn["ok"] is True)
    raise NotImplementedError("Module 7: implement actions_done - see the lab")


def summary(actions):
    """Money added up per tool and target, plus every other change. One charge
    of $575 then equals two charges of $345 and $230."""
    money, other = {}, []
    for name, target, *values in actions:
        if name in MONEY:
            money[name, target] = round(money.get((name, target), 0) + float(values[0]), 2)
        else:
            other.append((name, target, *values))
    return money, sorted(other, key=str)


def passed(turns, right_actions):
    """True if the agent made exactly the right changes: none missing, none extra."""
    # TODO: compare the summary of what the agent did with the summary of right_actions
    raise NotImplementedError("Module 7: implement passed - see the lab")


def check_support_desk():
    right = read_json(SUPPORT_DESK / "right_answers.json")
    total = 0
    print(f"{'':5}{'run 1':7}{'run 2':7}right answer")
    for cid, actions in right.items():
        row = [passed(load_conversation(SUPPORT_DESK / "runs" / f"sonnet-{run}-{cid}.jsonl"), actions)
               for run in (1, 2)]
        total += sum(row)
        cells = "".join(f"{'pass' if ok else 'FAIL':7}" for ok in row)
        print(f"{cid:5}{cells}{describe(actions)}")
    print(f"{total} of {2 * len(right)} conversations end with exactly the right changes")


def check_pass(path):
    right = read_json(REFUNDS / "right_answers.json")
    requests = load_pass(path)
    missed = [rid for rid in right if not passed(requests[rid], right[rid])]
    for rid in missed:
        print(f"{rid}  did: {describe(actions_done(requests[rid]))}  |  right: {describe(right[rid])}")
    print(f"{len(right) - len(missed)} of {len(right)} requests end with exactly the right refunds")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        check_pass(sys.argv[1])
    else:
        check_support_desk()
