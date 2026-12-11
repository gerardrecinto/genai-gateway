"""Keyword retrieval with BM25. No vector store and no dependencies."""

import math
import re
from dataclasses import dataclass

STOPWORDS = frozenset(
    "a an and are as at be by do does for from how i in is it of on or that the this to was what when which why with you your".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_\-]+", text.lower()) if t not in STOPWORDS]


@dataclass(frozen=True)
class Chunk:
    source: str
    index: int
    text: str

    @property
    def id(self) -> str:
        return f"{self.source}#{self.index}"


def chunk_document(source: str, text: str, max_words: int = 45) -> list[Chunk]:
    """Split on blank lines, then merge short paragraphs up to max_words."""
    chunks: list[Chunk] = []
    buf: list[str] = []
    size = 0
    for para in (p.strip() for p in text.split("\n\n")):
        if not para or para.startswith("#"):
            continue
        words = len(para.split())
        if buf and size + words > max_words:
            chunks.append(Chunk(source, len(chunks), " ".join(buf)))
            buf, size = [], 0
        buf.append(para)
        size += words
    if buf:
        chunks.append(Chunk(source, len(chunks), " ".join(buf)))
    return chunks


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self._tf = [self._counts(tokenize(c.text)) for c in chunks]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = (sum(self._len) / len(chunks)) if chunks else 0.0
        df: dict[str, int] = {}
        for tf in self._tf:
            for term in tf:
                df[term] = df.get(term, 0) + 1
        n = len(chunks)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    @staticmethod
    def _counts(tokens: list[str]) -> dict[str, int]:
        out: dict[str, int] = {}
        for t in tokens:
            out[t] = out.get(t, 0) + 1
        return out

    def search(self, query: str, k: int = 3) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        scored = []
        for i, tf in enumerate(self._tf):
            score = 0.0
            for t in terms:
                f = tf.get(t, 0)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self._len[i] / self._avg)
                score += self._idf[t] * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((self.chunks[i], score))
        scored.sort(key=lambda x: (-x[1], x[0].id))
        return scored[:k]
