"""The EVALKIT_MODE run-mode ladder.

Every lab in this course runs in one of three modes, selected by the
EVALKIT_MODE environment variable:

- replay (default): no model calls. An OpenAI-compatible replay server
  (evalkit.replay) serves recorded real-model completions from the shipped
  fixture packs. $0, no downloads, byte-identical for every student.
- ollama: a local model served by Ollama's OpenAI-compatible endpoint.
- api: any OpenAI-compatible API endpoint (a provider directly, or a
  LiteLLM proxy in front of one). Requires EVALKIT_API_BASE_URL and
  EVALKIT_API_KEY.
"""

import os

REPLAY = "replay"
OLLAMA = "ollama"
API = "api"
_VALID = (REPLAY, OLLAMA, API)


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
    if m == OLLAMA:
        return os.getenv("EVALKIT_OLLAMA_URL", "http://localhost:11434/v1"), "ollama"
    base_url = os.getenv("EVALKIT_API_BASE_URL")
    api_key = os.getenv("EVALKIT_API_KEY")
    if not base_url or not api_key:
        raise RuntimeError(
            "EVALKIT_MODE=api requires EVALKIT_API_BASE_URL and EVALKIT_API_KEY to be set"
        )
    return base_url, api_key
