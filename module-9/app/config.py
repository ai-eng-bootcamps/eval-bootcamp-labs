"""SupportMate configuration.

Versions are config flags, not forks: APP_VERSION selects the pipeline
(v1 = single LLM call; later modules add v2 = +RAG and v3 = +tools), and
PROMPT_VERSION selects the system prompt. Module 0 uses v1 for both.

MODEL is the family-level model name sent on every request; it is also the
model component of the replay fixture key. The exact recorded model id lives
in each fixture pack's provenance record, not in code. In a live mode,
override it with the model name your endpoint serves
(e.g. SUPPORTMATE_MODEL=gemini-3.5-flash-lite).
"""

import os

APP_VERSION = os.getenv("SUPPORTMATE_APP_VERSION", "v1")
PROMPT_VERSION = os.getenv("SUPPORTMATE_PROMPT_VERSION", "v1")
MODEL = os.getenv("SUPPORTMATE_MODEL", "claude-sonnet")
