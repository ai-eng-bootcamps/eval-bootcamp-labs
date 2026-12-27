"""SupportMate, instrumented. v1 (single call), v2 (RAG), and v3 (agent), by flag.

v1 (Modules 0-5): one model call, facts baked into the system prompt.

v2 (Module 6): RAG. Each /chat request RETRIEVES the most relevant Nimbus
help-center passages (app/rag.py), records a retrieval span, then GENERATES an
answer grounded in them.

v3 (Module 7): the tool-using agent. v3 keeps v2's retrieval step and adds two
mocked tools (app/tools.py): lookup_order and issue_refund. A request is now a
LOOP - the model emits a tool call, the app runs the (deterministic) mocked
tool and feeds the result back, and this repeats until the model answers. A
single answer has become a TRAJECTORY: an ordered sequence of tool calls with
their results, ending in a final answer. APP_VERSION=v3 selects this path; it is
a config flag, not a fork.

The tool protocol is text-based: the model responds with a single JSON object
per turn - a tool call {"tool": ..., "arguments": ...} or a final answer
{"answer": ...}. Each model turn is one replay key (turn = step in the loop), so
the whole trajectory replays deterministically through the same replay server
the earlier modules used.

Every /chat request becomes a Langfuse trace: a root span, a nested retrieval
span (v2/v3), one generation observation per model turn, and - new in v3 - a
nested tool span per tool call carrying the tool name, arguments, and result.

Replay-mode honesty carries into the traces: token counts are ESTIMATES and
latencies are SIMULATED (see the pack's provenance record). Retrieval and the
tools run genuinely in every mode; only the generation turns are replayed.
"""

import json
import time

from langfuse import propagate_attributes
from openai import OpenAI

from app import config, tracing
from app.prompts import system_prompt
from evalkit import modes

_client: OpenAI | None = None

MAX_AGENT_STEPS = 10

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
    """v3 answers as the agent, v2 from the RAG prompt, else the configured prompt."""
    if config.APP_VERSION == "v3":
        return "agent"
    if config.APP_VERSION == "v2":
        return "rag"
    return config.PROMPT_VERSION


def build_messages(question: str, history: list[dict], context: str | None = None) -> list[dict]:
    """The full message list for one v1/v2 turn."""
    system = system_prompt(prompt_version())
    if context is not None:
        system = f"{system}\n\nRetrieved Nimbus help-center passages:\n{context}"
    messages = [{"role": "system", "content": system}]
    for t in history:
        messages.append({"role": "user", "content": t["user"]})
        messages.append({"role": "assistant", "content": t["assistant"]})
    messages.append({"role": "user", "content": question})
    return messages


def _call_model(messages: list[dict], root, model_turn: int, conversation_id: str,
                run_index: int, pv: str) -> tuple[str, object, dict]:
    """One model turn as a nested generation observation. Returns (text, usage,
    replayed-extra)."""
    generation = root.start_observation(
        name=f"chat {config.MODEL}", as_type="generation",
        model=config.MODEL, input=messages,
    )
    t0 = time.time_ns()
    resp = client().chat.completions.create(
        model=config.MODEL,
        messages=messages,
        extra_body={"evalkit": {
            "prompt_version": pv,
            "app_version": config.APP_VERSION,
            "conversation_id": conversation_id,
            "turn": model_turn,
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
    end_ns = t0 + int(replayed["latency_ms"]) * 1_000_000 if replayed.get("latency_ms") else None
    generation.end(end_time=end_ns)
    return text, usage, replayed


def _run_agent(question: str, root, conversation_id: str, run_index: int, context: str | None):
    """v3 agent loop: model -> tool call -> mocked result -> model -> ... -> answer.

    Records one generation observation per model turn and one tool span per tool
    call. Returns (final_answer, steps, last_usage)."""
    from app import tools

    tool_backend = tools.MockTools(tools.load_state())
    system = system_prompt("agent")
    if context is not None:
        system = f"{system}\n\nRetrieved Nimbus help-center passages:\n{context}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": question}]

    steps: list[dict] = []
    final = ""
    last_usage = None
    for model_turn in range(1, MAX_AGENT_STEPS + 1):
        text, usage, _ = _call_model(messages, root, model_turn, conversation_id, run_index, "agent")
        last_usage = usage or last_usage
        try:
            obj = json.loads(text)
        except (ValueError, TypeError):
            final = text  # not JSON: treat as the final answer
            steps.append({"type": "answer", "content": final})
            break
        if "answer" in obj:
            final = obj["answer"]
            steps.append({"type": "answer", "content": final})
            break
        name, arguments = obj.get("tool"), obj.get("arguments") or {}
        result = tool_backend.call(name, arguments)
        # The masking hook does not cover span names, and a live model can make up
        # a tool name with customer text in it, so only known names go in one.
        known = name in [t["name"] for t in tools.TOOL_SCHEMAS]
        span = root.start_observation(
            name=f"tool {name}" if known else "tool unknown", as_type="span", input=arguments,
        )
        span.update(output=result, metadata={"gen_ai.operation.name": "execute_tool",
                                              "tool_name": name})
        span.end()
        steps.append({"type": "tool", "tool": name, "arguments": arguments, "result": result})
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user",
                         "content": f"Tool result for {name}: {json.dumps(result)}"})
    else:
        final = final or "(the agent did not reach a final answer)"
    return final, steps, last_usage


def answer(question: str, conversation_id: str = "adhoc", run_index: int = 0,
           turn: int = 1, history: list[dict] | None = None,
           user_id: str | None = None) -> dict:
    """Answer one request. v1: single call. v2: retrieve then generate. v3: the
    agent loop (retrieve, then model/tool turns until a final answer)."""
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
        if config.APP_VERSION in ("v2", "v3"):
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

        if config.APP_VERSION == "v3":
            text, steps, usage = _run_agent(question, root, conversation_id, run_index, context)
            root.update(output=text)
            root.end()
            return {
                "answer": text,
                "steps": steps,
                "model": config.MODEL,
                "mode": modes.mode(),
                "usage": usage.model_dump() if usage else None,
                "retrieved": [c["chunk_id"] for c in retrieved],
                "trace_id": root.trace_id,
            }

        messages = build_messages(question, history, context=context)
        text, usage, replayed = _call_model(messages, root, turn, conversation_id, run_index, pv)
        end_ns = None
        if replayed.get("latency_ms"):
            end_ns = time.time_ns() + int(replayed["latency_ms"]) * 1_000_000
        root.update(output=text)
        root.end(end_time=end_ns)

    return {
        "answer": text,
        "model": config.MODEL,
        "mode": modes.mode(),
        "usage": usage.model_dump() if usage else None,
        "retrieved": [c["chunk_id"] for c in retrieved],
        "trace_id": root.trace_id,
    }
