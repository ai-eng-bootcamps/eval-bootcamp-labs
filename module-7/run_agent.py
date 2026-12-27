"""Run the 16 refund requests on the LLM picked in comparison.toml and save every turn.

    uv run python run_agent.py pass-1      saves my_runs/pass-1.jsonl
"""

import json
import sys
import time
from pathlib import Path

from openai import InternalServerError, RateLimitError

import tools
from compare_llm import connect, load_choice
from recordings import REFUNDS, read_lines

MAX_TURNS = 8
MAX_WAITS = 10


def parse(text):
    """The prompt asks for one JSON object; some LLMs wrap it in a code fence."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        turn = json.loads(text)
    except json.JSONDecodeError:
        return None
    if isinstance(turn, dict) and ("answer" in turn or isinstance(turn.get("tool"), str)):
        return turn
    return None


def ask(client, model, messages):
    """One call to the LLM. Waits when the provider's requests-per-minute limit is hit."""
    # The client would send a refused request twice more at once and use up the quota.
    client = client.with_options(max_retries=0)
    waits = 0
    while True:
        try:
            answer = client.chat.completions.create(model=model, messages=messages)
            return answer.choices[0].message.content or ""
        except (RateLimitError, InternalServerError) as error:
            if "PerDay" in str(error) or "insufficient_quota" in str(error) or waits == MAX_WAITS:
                raise  # waiting will not help
            waits += 1
            print("  limit reached or provider busy, waiting 30 seconds", flush=True)
            time.sleep(30)


def run_request(client, model, prompt, request):
    """The agent loop: call the LLM, run the tool it asks for, repeat until it answers."""
    mock = tools.MockTools(tools.load_state(REFUNDS / "orders.json"))
    messages = [{"role": "system", "content": prompt}, {"role": "user", "content": request["message"]}]
    turns = []
    for _ in range(MAX_TURNS):
        text = ask(client, model, messages)
        turn = parse(text)
        if turn is None:
            return turns + [{"turn": {"invalid": text}, "result": None}]
        if "answer" in turn:
            return turns + [{"turn": turn, "result": "sent"}]
        try:
            result = mock.call(turn["tool"], turn.get("arguments") or {})
        except (AttributeError, TypeError, ValueError) as error:
            result = {"error": f"bad arguments: {error}"}
        turns.append({"turn": turn, "result": result})
        messages += [
            {"role": "assistant", "content": text},
            {"role": "user", "content": "Tool result: " + json.dumps(result)},
        ]
    return turns


def main(name):
    choice = load_choice()
    if choice["provider"] == "replay":
        raise SystemExit("Pick an LLM in comparison.toml first: this script needs a live one.")
    client = connect(choice["provider"])
    prompt = (REFUNDS / "agent_prompt.md").read_text(encoding="utf-8")
    requests = read_lines(REFUNDS / "requests.jsonl")
    out_path = Path("my_runs") / f"{name}.jsonl"
    out_path.parent.mkdir(exist_ok=True)
    calls = 0
    with out_path.open("w", encoding="utf-8") as out:
        for request in requests:
            for turn in run_request(client, choice["model"], prompt, request):
                out.write(json.dumps({"cid": request["id"], **turn}, ensure_ascii=False) + "\n")
                calls += 1
            out.flush()
            print(request["id"], "done", flush=True)
    print(f"{calls} calls to {choice['model']}, saved in {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Give this pass a name, for example: uv run python run_agent.py pass-1")
    main(sys.argv[1])
