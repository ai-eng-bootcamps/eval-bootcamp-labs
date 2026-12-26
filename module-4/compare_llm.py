"""Compare one Module 0 question without changing the scored lab data."""

import json
from pathlib import Path
import tomllib

from openai import OpenAI


def main():
    root = Path(__file__).parent
    case = json.loads((root / "comparison.json").read_text(encoding="utf-8"))
    with (root / "comparison.toml").open("rb") as file:
        choice = tomllib.load(file)
    provider = choice["provider"]
    print(case["question"])
    if provider == "replay":
        print(case["source"], case["answer"], sep="\n")
        return
    if provider == "ollama":
        client = OpenAI(base_url="http://127.0.0.1:11434/v1", api_key="ollama")
    elif provider == "openai":
        client = OpenAI(base_url="https://api.openai.com/v1")
    else:
        raise ValueError("Choose replay, ollama or openai in comparison.toml")
    result = client.chat.completions.create(
        model=choice["model"],
        messages=[
            {"role": "system", "content": case["system"]},
            {"role": "user", "content": case["question"]},
        ],
    )
    print(result.model, result.choices[0].message.content, sep="\n")


if __name__ == "__main__":
    main()
