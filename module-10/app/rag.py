"""Retrieval for SupportMate v2 (RAG).

v2 answers a question in two steps: RETRIEVE the most relevant Nimbus
help-center passages from the corpus, then GENERATE an answer grounded in them.
This module owns the retrieve step; `app/supportmate.py` owns the wiring into
the traced request path and the generation call.

The index is built once per process over `data/corpus`, using the chunk config
named by SUPPORTMATE_CHUNK_CONFIG (default "sections"). Set it to "sentences" or
"whole_doc" to try another chunking. Module 6's deliberate-breakage experiment
does not use it: its breakage.py leaves two documents out of the index instead.

The embedder is evalkit's HashingEmbedder - a LABELED lexical stand-in, not a
real semantic embedding model (see evalkit/retrieval.py). Retrieval is genuine
and deterministic; it is not a claim about how a real embedding model performs.
"""

import os

from evalkit.retrieval import Index, chunk, load_corpus

CHUNK_CONFIG = os.getenv("SUPPORTMATE_CHUNK_CONFIG", "sections")
TOP_K = int(os.getenv("SUPPORTMATE_TOP_K", "5"))
CORPUS_DIR = os.getenv("SUPPORTMATE_CORPUS", "data/corpus")

_index: Index | None = None


def index() -> Index:
    global _index
    if _index is None:
        _index = Index(chunk(load_corpus(CORPUS_DIR), CHUNK_CONFIG))
    return _index


def retrieve(question: str, k: int = TOP_K) -> list[dict]:
    """Return the top-k retrieved chunks for a question."""
    return index().retrieve(question, k)


def format_context(chunks: list[dict]) -> str:
    """Render retrieved chunks as the context block injected into the prompt."""
    if not chunks:
        return "(no passages retrieved)"
    return "\n\n".join(
        f"[passage {i + 1}: {c['chunk_id']}]\n{c['text']}"
        for i, c in enumerate(chunks)
    )
