"""Load markdown files into chunks and check the data before indexing."""

from dataclasses import dataclass, field
from pathlib import Path

from genai_gateway.rag.bm25 import Chunk, chunk_document

MIN_WORDS = 8
MAX_WORDS = 160


@dataclass
class QualityReport:
    documents: int = 0
    chunks: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def load_corpus(directory: str | Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(Path(directory).glob("*.md")):
        chunks.extend(chunk_document(path.name, path.read_text(encoding="utf-8")))
    return chunks


def check_quality(directory: str | Path) -> QualityReport:
    """Empty files, tiny or huge chunks, and the same text under two sources."""
    report = QualityReport()
    seen: dict[str, str] = {}
    for path in sorted(Path(directory).glob("*.md")):
        report.documents += 1
        doc_chunks = chunk_document(path.name, path.read_text(encoding="utf-8"))
        if not doc_chunks:
            report.problems.append(f"{path.name}: no content")
        for c in doc_chunks:
            report.chunks += 1
            words = len(c.text.split())
            if words < MIN_WORDS:
                report.problems.append(f"{c.id}: {words} words, under {MIN_WORDS}")
            if words > MAX_WORDS:
                report.problems.append(f"{c.id}: {words} words, over {MAX_WORDS}")
            key = " ".join(c.text.lower().split())
            if key in seen:
                report.problems.append(f"{c.id}: same text as {seen[key]}")
            seen[key] = c.id
    return report
