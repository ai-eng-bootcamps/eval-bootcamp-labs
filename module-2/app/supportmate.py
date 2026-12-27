"""SupportMate v1: one LLM call per turn - system prompt + conversation so far
-> answer.

New since Module 1 (ordinary app evolution, not this module's lesson): the
app now handles multi-turn conversations. A request may carry the prior
turns as `history`, and the message list sent to the model includes them.
`user_id` is accepted for attribution; the uninstrumented app ignores it -
wiring it into traces is exactly what this module's lab builds.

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


def build_messages(question: str, history: list[dict]) -> list[dict]:
    """The full message list for one turn: system prompt, prior turns, question."""
    messages = [{"role": "system", "content": system_prompt(config.PROMPT_VERSION)}]
    for t in history:
        messages.append({"role": "user", "content": t["user"]})
        messages.append({"role": "assistant", "content": t["assistant"]})
    messages.append({"role": "user", "content": question})
    return messages


def answer(question: str, conversation_id: str = "adhoc", run_index: int = 0,
           turn: int = 1, history: list[dict] | None = None,
           user_id: str | None = None) -> dict:
    """Answer one turn of a customer conversation. Returns the reply plus call metadata."""
    messages = build_messages(question, history or [])
    resp = modes.complete(
        client(),
        model=config.MODEL,
        messages=messages,
        extra_body={"evalkit": {
            "prompt_version": config.PROMPT_VERSION,
            "app_version": config.APP_VERSION,
            "conversation_id": conversation_id,
            "turn": turn,
            "run_index": run_index,
        }},
    )
    return {
        "answer": resp.choices[0].message.content,
        "model": resp.model,
        "mode": modes.mode(),
        "usage": resp.usage.model_dump() if resp.usage else None,
    }
