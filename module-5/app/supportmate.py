"""SupportMate v1, instrumented (Module 2).

Every /chat request becomes a Langfuse trace: a root span for the request
with a nested generation observation for the model call. Session and user
attribution ride on every observation via propagate_attributes.

Replay-mode honesty, carried into the traces: the replay server returns the
pack's recorded usage and latency alongside each completion. Token counts
are ESTIMATES and latencies are SIMULATED (see the pack's provenance
record); the instrumentation records both and labels them in the
generation's metadata. In ollama/api mode the extra field is absent, usage
is the endpoint's real usage, and spans measure real wall-clock time.
"""

import time

from langfuse import propagate_attributes
from openai import OpenAI

from app import config, tracing
from app.prompts import system_prompt
from evalkit import modes

_client: OpenAI | None = None

REPLAY_METADATA_NOTE = (
    "replayed from recorded fixtures: token counts are estimates, "
    "latency is simulated (see pack provenance)"
)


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
    langfuse = tracing.get_langfuse()

    with propagate_attributes(
        session_id=conversation_id,
        user_id=user_id or "anonymous",
        metadata={
            "app_version": config.APP_VERSION,
            "prompt_version": config.PROMPT_VERSION,
            "mode": modes.mode(),
            "turn": str(turn),
        },
    ):
        root = langfuse.start_observation(
            name="supportmate.chat", as_type="span", input=question,
        )
        generation = root.start_observation(
            name=f"chat {config.MODEL}", as_type="generation",
            model=config.MODEL, input=messages,
        )
        t0 = time.time_ns()

        resp = client().chat.completions.create(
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
        text = resp.choices[0].message.content
        usage = resp.usage
        replayed = (resp.model_extra or {}).get("evalkit") or {}

        generation.update(
            output=text,
            usage_details={"input": usage.prompt_tokens, "output": usage.completion_tokens}
            if usage else None,
            metadata={"replay_note": REPLAY_METADATA_NOTE} if replayed else None,
        )

        # In replay mode the server answers instantly. Give the spans the
        # RECORDED latency as their duration (end = start + latency), so
        # latency dashboards show the pack's simulated-but-deterministic
        # values instead of near-instant replay times. In real mode
        # `replayed` is empty and spans measure real time.
        end_ns = None
        if replayed.get("latency_ms"):
            end_ns = t0 + int(replayed["latency_ms"]) * 1_000_000
        generation.end(end_time=end_ns)
        root.update(output=text)
        root.end(end_time=end_ns)

    return {
        "answer": text,
        "model": resp.model,
        "mode": modes.mode(),
        "usage": usage.model_dump() if usage else None,
        "trace_id": root.trace_id,
    }
