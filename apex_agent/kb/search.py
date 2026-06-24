from __future__ import annotations

import math
import re
from collections import Counter

from apex_agent.domain import KBHit, KnowledgeSearchResult
from apex_agent.kb.chunking import KBChunk, chunk_markdown


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 2]


class KnowledgeIndex:
    """Tiny Okapi-BM25 index over KB chunks (offline, citation-friendly)."""

    def __init__(self, chunks: list[KBChunk], *, k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self._doc_tokens: list[list[str]] = [_tokenize(c.text) for c in chunks]
        self._doc_len = [len(t) for t in self._doc_tokens]
        self._avgdl = (sum(self._doc_len) / len(self._doc_len)) if self._doc_len else 0.0
        self._df: dict[str, int] = {}
        for tokens in self._doc_tokens:
            for term in set(tokens):
                self._df[term] = self._df.get(term, 0) + 1
        self._N = len(chunks)

    @classmethod
    def from_markdown(cls, md: str) -> KnowledgeIndex:
        return cls(chunk_markdown(md))

    def search(self, query: str, *, top_k: int = 5) -> KnowledgeSearchResult:
        q_tokens = _tokenize(query)
        if not q_tokens or not self.chunks:
            return KnowledgeSearchResult(query=query, hits=[])

        scores = [0.0 for _ in self.chunks]
        for term in q_tokens:
            df = self._df.get(term, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (self._N - df + 0.5) / (df + 0.5))
            for i, tokens in enumerate(self._doc_tokens):
                f = tokens.count(term)
                if f == 0:
                    continue
                dl = self._doc_len[i]
                denom = f + self.k1 * (1 - self.b + self.b * (dl / (self._avgdl or 1.0)))
                scores[i] += idf * (f * (self.k1 + 1)) / denom

        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        hits: list[KBHit] = []
        for i in ranked:
            if scores[i] <= 0:
                continue
            c = self.chunks[i]
            excerpt = c.text.strip().replace("\n", " ")
            if len(excerpt) > 320:
                excerpt = excerpt[:317] + "..."
            hits.append(
                KBHit(chunk_id=c.chunk_id, title=c.title, score=float(scores[i]), excerpt=excerpt)
            )
        return KnowledgeSearchResult(query=query, hits=hits)
