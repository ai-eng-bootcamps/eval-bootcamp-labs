"""Print one recorded conversation.

    uv run python read.py data/support-desk/runs/sonnet-1-c7.jsonl
    uv run python read.py data/refunds/runs/haiku-1.jsonl h01
"""

import json
import sys
import textwrap

from recordings import load_conversation, load_pass


def show(turns):
    for turn in turns:
        if turn["who"] == "tool":
            text = f"{turn['name']} {json.dumps(turn['args'])} -> {json.dumps(turn['result'])}"
        else:
            text = turn["text"]
        lines = [part for line in text.splitlines() for part in textwrap.wrap(line, 84)]
        print(f"{turn['who'].upper():10}" + ("\n" + " " * 10).join(lines))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        show(load_pass(sys.argv[1])[sys.argv[2]])
    else:
        show(load_conversation(sys.argv[1]))
