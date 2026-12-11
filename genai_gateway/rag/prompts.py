"""Versioned prompts. The version is recorded with every answer and every eval run."""

PROMPTS: dict[str, str] = {
    "v1": "Use the context to answer the question.\n\nContext:\n{context}\n\nQuestion: {question}\nAnswer:",
    "v2": (
        "Answer only from the context. Cite the source id in square brackets after each claim. "
        "If the context does not contain the answer, say you don't know.\n\n"
        "Context:\n{context}\n\nQuestion: {question}\nAnswer:"
    ),
}
DEFAULT_VERSION = "v2"


def render(version: str, question: str, context: str) -> str:
    if version not in PROMPTS:
        raise KeyError(f"unknown prompt version {version!r}; have {sorted(PROMPTS)}")
    return PROMPTS[version].format(question=question, context=context)
