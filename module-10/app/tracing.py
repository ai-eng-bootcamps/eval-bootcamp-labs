"""Langfuse client and PII masking hook for SupportMate (created in Module 2).

One client per process, created lazily, with the masking hook registered at
construction - so every observation's input, output, and metadata passes
through mask() before the SDK buffers it for export. Names, ids, tags,
status messages, propagated attributes and exception text do not pass
through it, so keep customer text out of them. Connection settings default
to the course compose stack's headless-init values, so no environment
variables are needed for the lab.
"""

import os
import re

from langfuse import Langfuse

# Deliberately blunt patterns: at the trace boundary, over-masking is a
# nuisance and under-masking is an incident.
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+\d{1,2}[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}")


def mask_text(text: str) -> str:
    """Replace emails and phone numbers in one string with redaction markers."""
    return PHONE_RE.sub("[phone-redacted]", EMAIL_RE.sub("[email-redacted]", text))


def mask(*, data, **kwargs):
    """Langfuse masking hook: recursively mask every string in a payload.

    The SDK calls this with each observation's input, output, and metadata.
    What this function returns is exported in place of the value it was given.
    """
    if isinstance(data, str):
        return mask_text(data)
    if isinstance(data, dict):
        return {mask(data=k): mask(data=v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [mask(data=v) for v in data]
    return data


_client: Langfuse | None = None


def get_langfuse() -> Langfuse:
    global _client
    if _client is None:
        _client = Langfuse(
            public_key=os.getenv("LANGFUSE_PUBLIC_KEY", "pk-lf-supportmate-local"),
            secret_key=os.getenv("LANGFUSE_SECRET_KEY", "sk-lf-supportmate-local"),
            host=os.getenv("LANGFUSE_HOST", "http://localhost:3000"),
            mask=mask,
        )
    return _client
