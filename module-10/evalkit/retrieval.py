"""Retrieval toolkit for SupportMate v2 (RAG) - corpus loading, chunking,
embedding, and a tiny vector index.

WHAT THIS EMBEDDER IS, AND IS NOT (read this before trusting any number):

`HashingEmbedder` is a DETERMINISTIC LEXICAL STAND-IN, not a real semantic
embedding model. It feature-hashes the words of a text into a fixed-length
vector and L2-normalizes it, so cosine similarity between two texts is really a
measure of how many words they SHARE. It runs offline with zero downloads and
returns byte-identical vectors on every machine - which is exactly what makes
the retrieval metrics in this lab reproducible for every student.

What it buys you: the retrieval-eval HARNESS is real. recall@5, MRR, the
deliberate-breakage experiment, and the failure-localization decision tree are
genuine, deterministic computations, and everything you learn about MEASURING
and DEBUGGING retrieval transfers directly to a real system.

What it does NOT buy you: a lesson about how good real embedding retrieval is.
A real model (OpenAI, Voyage, a sentence-transformer) captures MEANING, so it
retrieves a chunk phrased completely differently from the query. This stand-in
only sees shared words, so a paraphrased question misses. Do NOT read this
module's absolute recall numbers as "this is how RAG retrieval performs" - read
them as "this is how you measure and localize retrieval, exercised on a lexical
stand-in." Setting `ollama` or `api` mode does not change the embedder. To use a
real one, replace `HashingEmbedder` below, and the same evaluation code scores it
unchanged.

Embeddings are DATA, not a running model: in this authoring environment the
hosted embedding APIs are network-blocked, so the course ships this labeled
stand-in rather than precomputed real vectors. The distinction is loud on
purpose (see the module reading).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np

# A small stopword list so the lexical signal is carried by content words, not
# by "the"/"to"/"is". Deliberately short - this is a stand-in, not a search
# engine.
STOPWORDS = frozenset("""
a an and are as at be by for from has have how in is it its of on or that the
this to was will with you your do does can what when where which who whom why
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lowercase, split on non-alphanumerics, drop stopwords and 1-char tokens."""
    return [t for t in _TOKEN_RE.findall(text.lower())
            if t not in STOPWORDS and len(t) > 1]


def load_corpus(corpus_dir: str | Path = "data/corpus",
                exclude: frozenset[str] = frozenset()) -> list[dict]:
    """Load every *.md doc, split into sections by the `## ` headings.

    Returns a list of docs, each {doc_id, title, sections:[{section_id, heading,
    text}]}. The section_id is a slug of the heading, unique within the doc.

    `exclude` names doc_ids to leave OUT of the corpus. It exists to model a real
    indexing regression: a reindex job that silently dropped a set of documents.
    The deliberate-breakage experiment builds one index with the full corpus and
    one with a couple of docs excluded, and watches recall and MRR fall.
    """
    docs = []
    for path in sorted(Path(corpus_dir).glob("*.md")):
        if path.stem in exclude:
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        title = lines[0].lstrip("# ").strip() if lines else path.stem
        sections, heading, buf = [], None, []

        def flush():
            if heading is not None and buf:
                sections.append({
                    "section_id": _slug(heading),
                    "heading": heading,
                    "text": "\n".join(buf).strip(),
                })

        for line in lines[1:]:
            if line.startswith("## "):
                flush()
                heading, buf = line[3:].strip(), []
            elif heading is not None:
                buf.append(line)
        flush()
        docs.append({"doc_id": path.stem, "title": title, "sections": sections})
    return docs


def _slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def chunk(docs: list[dict], config: str = "sections") -> list[dict]:
    """Split the corpus into chunks under one of the named configs.

    Every chunk carries `covers`: the list of (doc_id, section_id) pairs whose
    content it contains. Retrieval relevance is defined against `covers`, so
    recall/MRR are comparable across configs even though the chunk boundaries
    (and chunk_ids) differ.

    - "sections"  : one chunk per corpus section. The sensible default: each
                    chunk is a coherent, self-contained unit.
    - "whole_doc" : one chunk per document (coarse - a chunk is a whole article,
                    covering all its sections).
    - "sentences" : one chunk per sentence-sized fragment (fine - each section is
                    shattered into many tiny chunks, diluting its signal).
    """
    if config == "sections":
        return [
            {"chunk_id": f"{d['doc_id']}#{s['section_id']}",
             "text": f"{s['heading']}\n{s['text']}",
             "covers": [(d["doc_id"], s["section_id"])]}
            for d in docs for s in d["sections"]
        ]
    if config == "whole_doc":
        out = []
        for d in docs:
            text = "\n".join(f"{s['heading']}\n{s['text']}" for s in d["sections"])
            out.append({
                "chunk_id": f"{d['doc_id']}#all",
                "text": f"{d['title']}\n{text}",
                "covers": [(d["doc_id"], s["section_id"]) for s in d["sections"]],
            })
        return out
    if config == "sentences":
        out = []
        for d in docs:
            for s in d["sections"]:
                frags = [f for f in re.split(r"(?<=[.:])\s+|\n+", s["text"]) if f.strip()]
                for i, frag in enumerate(frags):
                    out.append({
                        "chunk_id": f"{d['doc_id']}#{s['section_id']}#{i}",
                        "text": frag.strip(),
                        "covers": [(d["doc_id"], s["section_id"])],
                    })
        return out
    raise ValueError(f"unknown chunk config {config!r}; "
                     "known: sections, whole_doc, sentences")


class HashingEmbedder:
    """Deterministic lexical stand-in embedder (see module docstring).

    Feature-hashes content-word counts into a fixed-dim vector, L2-normalized so
    the dot product of two embeddings is their cosine similarity. Uses a stable
    hash (md5), so vectors are byte-identical across machines and runs - unlike
    Python's built-in salted hash().
    """

    def __init__(self, dims: int = 1024):
        self.dims = dims

    def _index(self, token: str) -> int:
        return int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16) % self.dims

    def embed(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dims, dtype=np.float64)
        for token in tokenize(text):
            vec[self._index(token)] += 1.0
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec

    def embed_all(self, texts: list[str]) -> np.ndarray:
        return np.vstack([self.embed(t) for t in texts]) if texts else np.zeros((0, self.dims))


class Index:
    """A tiny in-memory vector index over a list of chunks."""

    def __init__(self, chunks: list[dict], embedder: HashingEmbedder | None = None):
        self.chunks = chunks
        self.embedder = embedder or HashingEmbedder()
        self.matrix = self.embedder.embed_all([c["text"] for c in chunks])

    def retrieve(self, query: str, k: int = 5) -> list[dict]:
        """Return the top-k chunks for a query, each with its similarity `score`.

        Ties break deterministically by chunk_id, so the ranking is stable for
        every student.
        """
        if not self.chunks:
            return []
        q = self.embedder.embed(query)
        scores = self.matrix @ q
        order = sorted(range(len(self.chunks)),
                       key=lambda i: (-scores[i], self.chunks[i]["chunk_id"]))
        out = []
        for i in order[:k]:
            hit = dict(self.chunks[i])
            hit["score"] = float(scores[i])
            out.append(hit)
        return out
