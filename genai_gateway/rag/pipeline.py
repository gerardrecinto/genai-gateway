"""Retrieve, build the prompt, call the provider, return the answer with its sources."""

import time
from dataclasses import dataclass

from genai_gateway.providers.base import ModelProvider
from genai_gateway.rag.bm25 import BM25Index, Chunk
from genai_gateway.rag.prompts import DEFAULT_VERSION, render


@dataclass
class RagAnswer:
    answer: str
    sources: list[str]
    retrieved: list[Chunk]
    prompt_version: str
    retrieval_ms: float
    model_ms: float
    prompt_tokens: int
    completion_tokens: int


def answer_question(
    question: str,
    index: BM25Index,
    provider: ModelProvider,
    prompt_version: str = DEFAULT_VERSION,
    k: int = 3,
) -> RagAnswer:
    t0 = time.perf_counter()
    hits = index.search(question, k)
    t1 = time.perf_counter()
    context = "\n".join(f"[{c.id}] {c.text}" for c, _ in hits)
    prompt = render(prompt_version, question, context)
    resp = provider.generate(prompt, None)
    t2 = time.perf_counter()
    return RagAnswer(
        answer=resp.text,
        sources=[c.id for c, _ in hits],
        retrieved=[c for c, _ in hits],
        prompt_version=prompt_version,
        retrieval_ms=(t1 - t0) * 1000,
        model_ms=(t2 - t1) * 1000,
        prompt_tokens=resp.prompt_tokens,
        completion_tokens=resp.completion_tokens,
    )
