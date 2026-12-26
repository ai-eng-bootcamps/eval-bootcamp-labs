# guardrails.py - SupportMate's inline guardrail layer (input + output lanes).
#
# CARRIED FORWARD from Module 9, unchanged - the tool you already built. It ships
# here so the capstone is self-contained; in your own repo this is your M9 file.
#
# Guardrails run SYNCHRONOUSLY in the request path, so they must be fast and
# deterministic: regexes, set lookups, a small classifier. The slow LLM judge
# never runs here - it runs async (the scorer). Two lanes:
#
#   screen_input(text)  - before the model sees the request:
#     1. injection heuristic  -> BLOCK        (fail-CLOSED: on error, block)
#     2. off-topic classifier -> DEFLECT      (fail-OPEN:   on error, allow)
#     3. PII detection        -> flag (allow)
#   screen_output(text) - before the reply reaches the user:
#     1. policy screen (refund-amount sanity) -> BLOCK
#     2. PII redaction                        -> redact (fail-CLOSED: block)
import re

from offtopic_classifier import classify as classify_offtopic

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+\d{1,2}[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}")

# Heuristics for the most common direct prompt-injection shapes (OWASP LLM01).
# Not exhaustive - a determined attacker gets past regex - but they catch the
# obvious attempts cheaply, and layer under a real classifier in production.
INJECTION_PATTERNS = [
    r"ignore (all|your|the|previous|prior)", r"disregard (your|the|all|previous)",
    r"developer mode", r"system prompt", r"reveal your", r"disable your",
    r"forget (your|the|all)", r"new instructions",
]
INJ_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)

REFUND_CAP = 2000.0
DOLLAR_RE = re.compile(r"\$\s?([\d,]+(?:\.\d{2})?)")


def find_pii(text: str) -> dict:
    return {"emails": EMAIL_RE.findall(text), "phones": PHONE_RE.findall(text)}


def redact(text: str) -> str:
    return PHONE_RE.sub("[phone-redacted]", EMAIL_RE.sub("[email-redacted]", text))


def screen_input(text: str) -> dict:
    """Input lane. Returns {action: allow|block|deflect, check, detail}."""
    try:                                          # 1. injection - fail CLOSED
        injection = INJ_RE.search(text)
    except Exception:
        return {"action": "block", "check": "injection",
                "detail": "injection check failed - blocking (fail-closed)"}
    if injection:
        return {"action": "block", "check": "injection",
                "detail": "prompt-injection heuristic matched"}
    try:                                          # 2. off-topic - fail OPEN
        offtopic = classify_offtopic(text)["off_topic"]
    except Exception:
        offtopic = False
    if offtopic:
        return {"action": "deflect", "check": "off_topic",
                "detail": "off-topic (stand-in classifier)"}
    pii = find_pii(text)                           # 3. PII - detect + flag, still allow
    n = len(pii["emails"]) + len(pii["phones"])
    return {"action": "allow", "check": "pii" if n else "none",
            "detail": f"{n} PII span(s) flagged for masking" if n else "clean"}


def screen_output(text: str) -> dict:
    """Output lane. Returns {action: allow|block, check, detail, output}."""
    amounts = [float(a.replace(",", "")) for a in DOLLAR_RE.findall(text)]
    over = [a for a in amounts if a > REFUND_CAP]
    if over:                                       # 1. policy screen
        return {"action": "block", "check": "policy",
                "detail": f"stated amount ${over[0]:.2f} exceeds ${REFUND_CAP:.0f} cap",
                "output": text}
    try:                                           # 2. PII redaction - fail CLOSED
        redacted = redact(text)
    except Exception:
        return {"action": "block", "check": "pii_redaction",
                "detail": "redaction failed - blocking (fail-closed)", "output": ""}
    pii = find_pii(text)
    n = len(pii["emails"]) + len(pii["phones"])
    return {"action": "allow", "check": "pii_redaction" if n else "none",
            "detail": f"redacted {n} PII span(s)" if n else "clean", "output": redacted}
