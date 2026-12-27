"""The EVALKIT_MODE run-mode ladder.

Every lab in this course runs in one of four modes, selected by the
EVALKIT_MODE environment variable:

- replay (default): no model calls. An OpenAI-compatible replay server
  (evalkit.replay) serves recorded real-model completions from the shipped
  fixture packs. $0, no downloads, byte-identical for every student.
- gemini: a Gemini model on Google's OpenAI-compatible endpoint. Its free tier
  is enough for the optional live exercises. Requires GEMINI_API_KEY.
- ollama: a local model served by Ollama's OpenAI-compatible endpoint.
- api: any OpenAI-compatible API endpoint (a provider directly, or a
  LiteLLM proxy in front of one). Requires EVALKIT_API_BASE_URL and
  EVALKIT_API_KEY.
"""

import os
import time

REPLAY = "replay"
GEMINI = "gemini"
OLLAMA = "ollama"
API = "api"
_VALID = (REPLAY, GEMINI, OLLAMA, API)

MAX_WAITS = 10


def mode() -> str:
    """Return the current run mode (EVALKIT_MODE, default: replay)."""
    m = os.getenv("EVALKIT_MODE", REPLAY).strip().lower()
    if m not in _VALID:
        raise ValueError(f"EVALKIT_MODE must be one of {list(_VALID)}, got {m!r}")
    return m


def connection() -> tuple[str, str]:
    """Return (base_url, api_key) for the current mode's OpenAI-compatible endpoint."""
    m = mode()
    if m == REPLAY:
        return os.getenv("EVALKIT_REPLAY_URL", "http://127.0.0.1:8090/v1"), "replay"
    if m == GEMINI:
        if not os.getenv("GEMINI_API_KEY"):
            raise RuntimeError(
                "Set the GEMINI_API_KEY environment variable, then open a new terminal."
            )
        return ("https://generativelanguage.googleapis.com/v1beta/openai/",
                os.environ["GEMINI_API_KEY"])
    if m == OLLAMA:
        return os.getenv("EVALKIT_OLLAMA_URL", "http://localhost:11434/v1"), "ollama"
    base_url = os.getenv("EVALKIT_API_BASE_URL")
    api_key = os.getenv("EVALKIT_API_KEY")
    if not base_url or not api_key:
        raise RuntimeError(
            "EVALKIT_MODE=api requires EVALKIT_API_BASE_URL and EVALKIT_API_KEY to be set"
        )
    return base_url, api_key


def complete(client, **request):
    """One chat completion. Waits when the provider's requests-per-minute limit is hit."""
    from openai import InternalServerError, RateLimitError

    if mode() != REPLAY:
        # The fixture key is for the replay server only: Gemini rejects unknown fields.
        request.pop("extra_body", None)
    retry_on = (RateLimitError,)
    if mode() == GEMINI:
        # The client would send a refused request twice more at once, which can use up
        # the free tier's daily quota. The loop below waits before it tries again.
        client = client.with_options(max_retries=0)
        retry_on = (RateLimitError, InternalServerError)
    waits = 0
    while True:
        try:
            return client.chat.completions.create(**request)
        except retry_on as error:
            if "PerDay" in str(error) or "insufficient_quota" in str(error) or waits == MAX_WAITS:
                raise  # waiting will not help
            waits += 1
            reason = ("requests-per-minute limit reached" if isinstance(error, RateLimitError)
                      else "the provider is busy")
            print(f"  {reason}, waiting 30 seconds", flush=True)
            time.sleep(30)
