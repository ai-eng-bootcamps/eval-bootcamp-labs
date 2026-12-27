"""SupportMate, instrumented. v1 (single call) and v2 (RAG), by config flag.

v1 (Modules 0-5): one model call, facts baked into the system prompt.

v2 (Module 6): RAG. Each /chat request first RETRIEVES the most relevant Nimbus
help-center passages (app/rag.py), records a retrieval span on the trace, then
GENERATES an answer grounded in the retrieved passages. APP_VERSION=v2 selects
this path; it is a config flag, not a fork, so the diff against v1 is exactly
"a retrieval step was added" - which is the diff the module teaches you to
evaluate.

Every /chat request becomes a Langfuse trace: a root span for the request, a
nested retrieval span (v2 only) carrying the retrieved chunk ids and scores, and
a nested generation observation for the model call.

Replay-mode honesty, carried into the traces: the replay server returns the
pack's recorded usage and latency alongside each completion. Token counts are
ESTIMATES and latencies are SIMULATED (see the pack's provenance record); the
instrumentation records both and labels them in the generation's metadata. In
a live mode the extra field is absent, usage is the endpoint's real usage,
and spans measure real wall-clock time. Retrieval is genuine in every mode (the
index runs locally); only the generation is replayed.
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


def prompt_version() -> str:
    """v2 always answers from the RAG prompt; v1 uses the configured prompt."""
    return "rag" if config.APP_VERSION == "v2" else config.PROMPT_VERSION


def build_messages(question: str, history: list[dict], context: str | None = None) -> list[dict]:
    """The full message list for one turn.

    v1: system prompt, prior turns, question. v2: the RAG system prompt with the
    retrieved passages appended as context, then prior turns and the question.
    """
    system = system_prompt(prompt_version())
    if context is not None:
        system = f"{system}\n\nRetrieved Nimbus help-center passages:\n{context}"
    messages = [{"role": "system", "content": system}]
    for t in history:
        messages.append({"role": "user", "content": t["user"]})
        messages.append({"role": "assistant", "content": t["assistant"]})
    messages.append({"role": "user", "content": question})
    return messages


def answer(question: str, conversation_id: str = "adhoc", run_index: int = 0,
           turn: int = 1, history: list[dict] | None = None,
           user_id: str | None = None) -> dict:
    """Answer one turn. v2 retrieves passages first and traces a retrieval span."""
    history = history or []
    langfuse = tracing.get_langfuse()
    pv = prompt_version()

    with propagate_attributes(
        session_id=conversation_id,
        user_id=user_id or "anonymous",
        metadata={
            "app_version": config.APP_VERSION,
            "prompt_version": pv,
            "mode": modes.mode(),
            "turn": str(turn),
        },
    ):
        root = langfuse.start_observation(
            name="supportmate.chat", as_type="span", input=question,
        )

        context = None
        retrieved: list[dict] = []
        if config.APP_VERSION == "v2":
            from app import rag
            retrieved = rag.retrieve(question)
            context = rag.format_context(retrieved)
            retrieval = root.start_observation(
                name="retrieve", as_type="span", input=question,
            )
            retrieval.update(
                output=[c["chunk_id"] for c in retrieved],
                metadata={
                    "gen_ai.operation.name": "retrieval",
                    "chunk_config": rag.CHUNK_CONFIG,
                    "top_k": rag.TOP_K,
                    "retrieved": [{"chunk_id": c["chunk_id"],
                                   "score": round(c["score"], 4)} for c in retrieved],
                },
            )
            retrieval.end()

        messages = build_messages(question, history, context=context)
        generation = root.start_observation(
            name=f"chat {config.MODEL}", as_type="generation",
            model=config.MODEL, input=messages,
        )
        t0 = time.time_ns()

        resp = modes.complete(
            client(),
            model=config.MODEL,
            messages=messages,
            extra_body={"evalkit": {
                "prompt_version": pv,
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
        "retrieved": [c["chunk_id"] for c in retrieved],
        "trace_id": root.trace_id,
    }
