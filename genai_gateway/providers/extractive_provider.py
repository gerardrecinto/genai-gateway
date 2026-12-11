"""Offline stand-in for a model, used by the eval harness and CI.

It picks the context sentence that overlaps the question most and cites its
source id. It reads one instruction from the prompt: if the prompt says to
say "don't know" when the context lacks the answer, it refuses when the best
overlap is weak. Prompt v1 has no such line, so it always answers. That gap
is what the eval gate catches. It is not model quality.
"""

import re

from genai_gateway.providers.base import ProviderResponse, approximate_token_count
from genai_gateway.rag.bm25 import tokenize

MIN_OVERLAP = 1


class ExtractiveProvider:
    name = "extractive"

    def generate(self, prompt: str, context: str | None) -> ProviderResponse:
        question = re.search(r"Question: (.*)\nAnswer:", prompt, re.S)
        ctx = re.search(r"Context:\n(.*)\n\nQuestion:", prompt, re.S)
        q_terms = set(tokenize(question.group(1))) if question else set()
        refuses = "say you don't know" in prompt
        best, best_overlap = None, 0
        for line in (ctx.group(1).splitlines() if ctx else []):
            m = re.match(r"\[([^\]]+)\] (.*)", line)
            if not m:
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", m.group(2)):
                overlap = len(q_terms & set(tokenize(sentence)))
                if overlap > best_overlap:
                    best, best_overlap = (m.group(1), sentence), overlap
        if best is None or (refuses and best_overlap < MIN_OVERLAP):
            text = "I don't know." if refuses else "It is covered in the documentation."
        else:
            text = f"{best[1]} [{best[0]}]"
        return ProviderResponse(text, self.name, approximate_token_count(prompt), approximate_token_count(text))
