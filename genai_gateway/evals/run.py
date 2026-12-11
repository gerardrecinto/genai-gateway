"""Eval harness for the RAG path.

    python -m genai_gateway.evals run --prompt v2 --gate
    python -m genai_gateway.evals compare

Exit code 1 means a metric fell below the baseline minus tolerance.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from genai_gateway.providers.extractive_provider import ExtractiveProvider
from genai_gateway.rag.bm25 import BM25Index, tokenize
from genai_gateway.rag.corpus import check_quality, load_corpus
from genai_gateway.rag.pipeline import answer_question
from genai_gateway.rag.prompts import PROMPTS

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
DEFAULT_CORPUS = ROOT / "corpus"
GOLDEN = HERE / "golden.jsonl"
BASELINE = HERE / "baseline.json"
HIGHER_IS_BETTER = ("recall_at_3", "mrr", "answer_correct", "groundedness", "citation_accuracy", "refusal_accuracy")


def percentile(values: list[float], p: float) -> float:
    s = sorted(values)
    if not s:
        return 0.0
    return s[min(len(s) - 1, int(round(p * (len(s) - 1))))]


def groundedness(answer: str, context: str) -> float:
    body = re.sub(r"\[[^\]]+\]", "", answer)
    terms = tokenize(body)
    if not terms:
        return 0.0
    ctx = set(tokenize(context))
    return sum(t in ctx for t in terms) / len(terms)


def run_eval(prompt_version: str, provider=None, corpus_dir=DEFAULT_CORPUS, golden_path=GOLDEN) -> dict:
    provider = provider or ExtractiveProvider()
    index = BM25Index(load_corpus(corpus_dir))
    rows = [json.loads(line) for line in Path(golden_path).read_text().splitlines() if line.strip()]
    rr, recall, correct, ground, cited, refused, totals = [], [], [], [], [], [], []
    for row in rows:
        out = answer_question(row["question"], index, provider, prompt_version)
        totals.append(out.retrieval_ms + out.model_ms)
        says_unknown = "don't know" in out.answer.lower()
        if row["answerable"]:
            ids = [s.split("#")[0] for s in out.sources]
            rank = ids.index(row["source"]) + 1 if row["source"] in ids else 0
            recall.append(1.0 if rank else 0.0)
            rr.append(1.0 / rank if rank else 0.0)
            correct.append(1.0 if row["must_contain"].lower() in out.answer.lower() else 0.0)
            cited.append(1.0 if any(f"[{s}]" in out.answer and s.startswith(row["source"]) for s in out.sources) else 0.0)
            if not says_unknown:
                ground.append(groundedness(out.answer, " ".join(c.text for c in out.retrieved)))
        else:
            refused.append(1.0 if says_unknown else 0.0)

    def mean(v):
        return round(sum(v) / len(v), 4) if v else 0.0

    return {
        "prompt_version": prompt_version,
        "questions": len(rows),
        "recall_at_3": mean(recall),
        "mrr": mean(rr),
        "answer_correct": mean(correct),
        "groundedness": mean(ground),
        "citation_accuracy": mean(cited),
        "refusal_accuracy": mean(refused),
        "latency_p50_ms": round(percentile(totals, 0.5), 3),
        "latency_p95_ms": round(percentile(totals, 0.95), 3),
    }


def gate(result: dict, baseline: dict) -> list[str]:
    tol = baseline.get("tolerance", 0.02)
    failures = []
    for m in HIGHER_IS_BETTER:
        floor = baseline[m] - tol
        if result[m] < floor:
            failures.append(f"{m}: {result[m]} is below {baseline[m]} minus {tol}")
    if result["latency_p95_ms"] > baseline["latency_p95_ms_max"]:
        failures.append(f"latency_p95_ms: {result['latency_p95_ms']} is above {baseline['latency_p95_ms_max']}")
    return failures


def _print(result: dict) -> None:
    print(f"prompt {result['prompt_version']}, {result['questions']} questions")
    for k, v in result.items():
        if k not in ("prompt_version", "questions"):
            print(f"  {k:20} {v}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="genai_gateway.evals")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--prompt", default="v2", choices=sorted(PROMPTS))
    r.add_argument("--gate", action="store_true")
    r.add_argument("--json", action="store_true")
    sub.add_parser("compare")
    sub.add_parser("quality")
    args = ap.parse_args(argv)

    if args.cmd == "quality":
        rep = check_quality(DEFAULT_CORPUS)
        print(f"{rep.documents} documents, {rep.chunks} chunks, {len(rep.problems)} problems")
        for p in rep.problems:
            print("  " + p)
        return 0 if rep.ok else 1
    if args.cmd == "compare":
        base = json.loads(BASELINE.read_text())
        code = 0
        for v in sorted(PROMPTS):
            res = run_eval(v)
            _print(res)
            fails = gate(res, base)
            print("  gate: " + ("PASS" if not fails else "FAIL"))
            for f in fails:
                print("    " + f)
            code |= 1 if fails else 0
        return 0
    res = run_eval(args.prompt)
    print(json.dumps(res, indent=2)) if args.json else _print(res)
    if args.gate:
        fails = gate(res, json.loads(BASELINE.read_text()))
        if fails:
            print("GATE FAIL")
            for f in fails:
                print("  " + f)
            return 1
        print("GATE PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
