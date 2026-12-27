"""Compare one Module 0 question without changing the scored lab data."""

import json
import os
from pathlib import Path
import tomllib

from openai import OpenAI


ROOT = Path(__file__).parent


def load_choice():
    with (ROOT / "comparison.toml").open("rb") as file:
        return tomllib.load(file)


def connect(provider):
    if provider == "gemini":
        if not os.environ.get("GEMINI_API_KEY"):
            raise SystemExit("Set the GEMINI_API_KEY environment variable, then open a new terminal.")
        return OpenAI(
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            api_key=os.environ["GEMINI_API_KEY"],
        )
    if provider == "ollama":
        return OpenAI(base_url="http://127.0.0.1:11434/v1", api_key="ollama")
    if provider == "openai":
        return OpenAI(base_url="https://api.openai.com/v1")
    raise ValueError("Choose replay, gemini, ollama or openai in comparison.toml")


def main():
    case = json.loads((ROOT / "comparison.json").read_text(encoding="utf-8"))
    choice = load_choice()
    provider = choice["provider"]
    print(case["question"])
    if provider == "replay":
        print(case["source"], case["answer"], sep="\n")
        return
    result = connect(provider).chat.completions.create(
        model=choice["model"],
        messages=[
            {"role": "system", "content": case["system"]},
            {"role": "user", "content": case["question"]},
        ],
    )
    print(result.model, result.choices[0].message.content, sep="\n")


if __name__ == "__main__":
    main()
