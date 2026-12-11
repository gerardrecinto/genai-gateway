"""Local gateway service. Run with:

    uvicorn genai_gateway.app:app --port 8000

Uses MockProvider by default (no API key, no network calls) and an
in-memory cache unless REDIS_URL is set and reachable.
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from genai_gateway.audit import configure_audit_logging
from genai_gateway.audit_chain import AuditChain
from genai_gateway.cache.cache_backend import get_cache_backend
from genai_gateway.classification import ClassificationPolicy
from genai_gateway.gateway import GenAIGateway, RateLimitExceeded
from genai_gateway.policy.rules import evaluate_policy
from genai_gateway.providers.azure_openai_provider import AzureOpenAIProvider
from genai_gateway.providers.extractive_provider import ExtractiveProvider
from genai_gateway.providers.mock_provider import MockProvider
from genai_gateway.rag.bm25 import BM25Index
from genai_gateway.rag.corpus import load_corpus
from genai_gateway.rag.pipeline import answer_question
from genai_gateway.rag.prompts import DEFAULT_VERSION, PROMPTS
from genai_gateway.rate_limit.token_bucket import TokenBucketLimiter
from genai_gateway.schemas import GatewayRequest, GatewayResponse
from genai_gateway.sensitive import install_log_redaction, redact

RATE_LIMIT_CAPACITY = int(os.environ.get("RATE_LIMIT_CAPACITY", "20"))
RATE_LIMIT_REFILL_PER_SECOND = float(os.environ.get("RATE_LIMIT_REFILL_PER_SECOND", "1"))
CACHE_TTL_SECONDS = int(os.environ.get("CACHE_TTL_SECONDS", "300"))

configure_audit_logging()
install_log_redaction()


def _audit_chain_from_env() -> AuditChain | None:
    path = os.environ.get("GATEWAY_AUDIT_CHAIN_PATH")
    if not path:
        return None
    key = os.environ.get("GATEWAY_AUDIT_KEY")
    if not key:
        raise RuntimeError("GATEWAY_AUDIT_CHAIN_PATH is set but GATEWAY_AUDIT_KEY is not; run `python -m genai_gateway.audit_chain keygen`")
    return AuditChain(path, key)


app = FastAPI(title="genai-gateway")

CORPUS_DIR = Path(os.environ.get("RAG_CORPUS_DIR", Path(__file__).resolve().parent.parent / "corpus"))
_rag_index = BM25Index(load_corpus(CORPUS_DIR)) if CORPUS_DIR.is_dir() else None
_rag_provider = AzureOpenAIProvider() if os.environ.get("RAG_PROVIDER") == "azure_openai" else ExtractiveProvider()
_rag_limiter = TokenBucketLimiter(RATE_LIMIT_CAPACITY, RATE_LIMIT_REFILL_PER_SECOND)

_gateway = GenAIGateway(
    provider=MockProvider(),
    cache=get_cache_backend(os.environ.get("REDIS_URL")),
    rate_limiter=TokenBucketLimiter(RATE_LIMIT_CAPACITY, RATE_LIMIT_REFILL_PER_SECOND),
    cache_ttl_seconds=CACHE_TTL_SECONDS,
    classification=ClassificationPolicy.from_env(),
    audit_chain=_audit_chain_from_env(),
)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/metrics")
def metrics_endpoint() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/generate", response_model=GatewayResponse)
def generate(request: GatewayRequest) -> GatewayResponse:
    try:
        return _gateway.handle(request)
    except RateLimitExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    client_id: str = Field(default="anonymous", max_length=100)
    prompt_version: str = DEFAULT_VERSION


@app.post("/ask")
def ask(request: AskRequest) -> dict:
    """Answer from the local corpus. Policy and redaction run before retrieval."""
    if _rag_index is None:
        raise HTTPException(status_code=503, detail="no corpus directory found")
    if request.prompt_version not in PROMPTS:
        raise HTTPException(status_code=422, detail=f"prompt_version must be one of {sorted(PROMPTS)}")
    if not _rag_limiter.allow(request.client_id):
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    if evaluate_policy(request.question).blocked:
        raise HTTPException(status_code=400, detail="Request blocked by policy.")
    out = answer_question(redact(request.question).text, _rag_index, _rag_provider, request.prompt_version)
    return {
        "answer": out.answer,
        "sources": out.sources,
        "prompt_version": out.prompt_version,
        "provider": _rag_provider.name,
        "retrieval_ms": round(out.retrieval_ms, 3),
        "model_ms": round(out.model_ms, 3),
    }
