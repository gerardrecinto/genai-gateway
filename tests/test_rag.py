import json
from pathlib import Path

import httpx
import pytest

from genai_gateway.evals.run import BASELINE, gate, main, run_eval
from genai_gateway.providers.azure_openai_provider import AzureOpenAIProvider
from genai_gateway.providers.extractive_provider import ExtractiveProvider
from genai_gateway.rag.bm25 import BM25Index, chunk_document
from genai_gateway.rag.corpus import check_quality, load_corpus
from genai_gateway.rag.pipeline import answer_question
from genai_gateway.rag.prompts import render

CORPUS = Path(__file__).resolve().parent.parent / "corpus"


def test_bm25_ranks_the_matching_chunk_first():
    chunks = chunk_document("a.md", "Cats purr when happy.\n\nTerraform state locks live in DynamoDB.")
    top = BM25Index(chunks).search("terraform state lock", 1)[0][0]
    assert "Terraform" in top.text


def test_bm25_returns_nothing_without_overlap():
    chunks = chunk_document("a.md", "Cats purr when happy.")
    assert BM25Index(chunks).search("kubernetes", 3) == []


def test_corpus_passes_its_own_quality_check():
    report = check_quality(CORPUS)
    assert report.ok, report.problems
    assert report.documents == 8


def test_quality_check_finds_empty_short_and_duplicate(tmp_path):
    (tmp_path / "empty.md").write_text("# only a heading\n")
    (tmp_path / "short.md").write_text("too short\n")
    text = "This paragraph is long enough to count as a real chunk of text for the check."
    (tmp_path / "one.md").write_text(text)
    (tmp_path / "two.md").write_text(text)
    problems = " ".join(check_quality(tmp_path).problems)
    assert "empty.md: no content" in problems
    assert "short.md#0" in problems and "under 8" in problems
    assert "two.md#0: same text as one.md#0" in problems


def test_unknown_prompt_version_is_rejected():
    with pytest.raises(KeyError):
        render("v9", "q", "c")


def test_answer_cites_the_right_source():
    index = BM25Index(load_corpus(CORPUS))
    out = answer_question("How do I release a stuck Terraform lock?", index, ExtractiveProvider(), "v2")
    assert "force-unlock" in out.answer
    assert out.sources[0].startswith("terraform_state_lock.md")


def test_v2_refuses_when_nothing_matches_and_v1_does_not():
    index = BM25Index(load_corpus(CORPUS))
    q = "What is the best pizza topping?"
    assert "don't know" in answer_question(q, index, ExtractiveProvider(), "v2").answer.lower()
    assert "don't know" not in answer_question(q, index, ExtractiveProvider(), "v1").answer.lower()


def test_gate_passes_v2_and_fails_v1():
    base = json.loads(BASELINE.read_text())
    assert gate(run_eval("v2"), base) == []
    failures = gate(run_eval("v1"), base)
    assert any(f.startswith("refusal_accuracy") for f in failures)


def test_gate_flags_each_metric_that_drops():
    base = json.loads(BASELINE.read_text())
    res = run_eval("v2")
    res["recall_at_3"] = 0.5
    res["latency_p95_ms"] = 999
    failures = gate(res, base)
    assert len(failures) == 2


def test_cli_exit_codes(capsys):
    assert main(["run", "--prompt", "v2", "--gate"]) == 0
    assert main(["run", "--prompt", "v1", "--gate"]) == 1
    assert "GATE FAIL" in capsys.readouterr().out


def _azure(handler):
    return AzureOpenAIProvider(
        endpoint="https://example.openai.azure.com/",
        api_key="k",
        deployment="gpt-demo",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_azure_provider_builds_the_request_and_parses_usage():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key"] = request.headers["api-key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}], "usage": {"prompt_tokens": 7, "completion_tokens": 2}})

    out = _azure(handler).generate("hello", None)
    assert seen["url"].startswith("https://example.openai.azure.com/openai/deployments/gpt-demo/chat/completions?api-version=")
    assert seen["key"] == "k" and seen["body"]["temperature"] == 0
    assert (out.text, out.prompt_tokens, out.completion_tokens, out.provider_name) == ("hi", 7, 2, "azure_openai")


def test_azure_provider_raises_on_http_error():
    with pytest.raises(httpx.HTTPStatusError):
        _azure(lambda r: httpx.Response(429, json={})).generate("hello", None)


def test_azure_provider_names_missing_settings(monkeypatch):
    for n in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT"):
        monkeypatch.delenv(n, raising=False)
    with pytest.raises(RuntimeError, match="AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT"):
        AzureOpenAIProvider()
