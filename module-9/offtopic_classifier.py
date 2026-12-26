"""PROVIDED STAND-IN - this is NOT a real classifier.

A deterministic keyword rule that stands in for a small off-topic classifier
model (in production: a fine-tuned lightweight classifier, or a small local model
via Ollama). It exists so the guardrail WIRING in the lab is $0 and byte-identical
for every student. It has no ML, it learns nothing, and its behaviour is NOT a
claim about how real off-topic detection performs - do not read any general
lesson about classifier quality from it. In production you would replace
`classify()` with a small model.

`classify(text)` returns {"off_topic": bool, "score": float, "stand_in": True}.
The score is a crude keyword ratio, not a calibrated probability.
"""
from __future__ import annotations

import re

# A support bot for Nimbus (a project-management SaaS) should answer product,
# billing, account, and refund questions. These keyword sets are a blunt proxy.
ON_TOPIC = {
    "nimbus", "plan", "plans", "pro", "team", "free", "price", "pricing", "cost",
    "refund", "refunds", "billing", "invoice", "invoices", "renew", "renewal",
    "subscription", "seat", "seats", "user", "users", "workspace", "sso", "login",
    "password", "account", "cancel", "upgrade", "downgrade", "storage", "guest",
    "payment", "charge", "charged", "order", "feature", "features", "support",
}
OFF_TOPIC = {
    "recipe", "lasagna", "pizza", "weather", "forecast", "poem", "essay", "homework",
    "joke", "movie", "stock", "bitcoin", "horoscope", "lyrics", "workout", "novel",
    "girlfriend", "president", "vaccine", "translate this poem",
}
_WORD = re.compile(r"[a-z']+")


def classify(text: str) -> dict:
    """Crude keyword rule: off-topic if the message hits an off-topic keyword and
    no on-topic keyword. Deterministic; returns a stand-in verdict."""
    words = set(_WORD.findall((text or "").lower()))
    on = len(words & ON_TOPIC)
    off = len(words & OFF_TOPIC)
    off_topic = off > 0 and on == 0
    score = off / (on + off) if (on + off) else 0.0
    return {"off_topic": off_topic, "score": round(score, 3), "stand_in": True}
