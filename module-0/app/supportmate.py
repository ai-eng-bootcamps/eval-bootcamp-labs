"""SupportMate v1: a single LLM call - system prompt + user question -> answer.

The model is reached through an OpenAI-compatible endpoint chosen by
EVALKIT_MODE (see evalkit.modes): the evalkit replay server (default), a
Gemini model, a local Ollama server, or any OpenAI-compatible API. In replay
mode every request carries explicit fixture-key metadata (prompt/app version,
conversation_id, turn, run_index) in the extra "evalkit" field, and the replay
server resolves recordings by that key. Live modes do not send it.
"""

from openai import OpenAI

from app import config
from app.prompts import system_prompt
from evalkit import modes

_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    if _client is None:
        base_url, api_key = modes.connection()
        _client = OpenAI(base_url=base_url, api_key=api_key)
    return _client


def answer(question: str, conversation_id: str = "adhoc", run_index: int = 0) -> dict:
    """Answer one customer question. Returns the reply plus call metadata."""
    resp = modes.complete(
        client(),
        model=config.MODEL,
        messages=[
            {"role": "system", "content": system_prompt(config.PROMPT_VERSION)},
            {"role": "user", "content": question},
        ],
        extra_body={"evalkit": {
            "prompt_version": config.PROMPT_VERSION,
            "app_version": config.APP_VERSION,
            "conversation_id": conversation_id,
            "turn": 1,
            "run_index": run_index,
        }},
    )
    return {
        "answer": resp.choices[0].message.content,
        "model": resp.model,
        "mode": modes.mode(),
        "usage": resp.usage.model_dump() if resp.usage else None,
    }
