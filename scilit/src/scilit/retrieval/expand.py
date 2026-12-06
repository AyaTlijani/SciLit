"""
SciLit - retrieval/expand.py
Multi-query search: one question becomes several searches, and their results are fused.

A research question often mixes several needs ("LoRA versus full fine-tuning in low-resource settings":
the method, the comparison, the setting). One search ranks the papers that match all of it at once;
papers that answer one part are missed. Tools like Consensus plan several searches per question.

  1 sub-queries   Qwen2.5-7B (temperature 0, JSON schema) rewrites the question as N_SUB short English
                  search queries, each about one aspect (the core topic, the method or mechanism, the
                  evaluation or comparison). A non-English question is answered with English queries,
                  since the corpus is English
  2 search        the original question + each sub-query, with the usual hybrid + rerank search,
                  one result per paper
  3 fusion        Reciprocal Rank Fusion over the paper rankings, score = sum 1 / (60 + rank); the
                  original question's list counts like any other, so a paper it ranks first stays high
  4 cache         sub-queries are saved (data/cache/subqueries.json): the same question gives the same
                  searches in every run, and an evaluation re-run needs no LLM call

Measured by retrieval_eval (systems "multi (EN/FR/AR/TN)") against hybrid_rerank on the same 30
questions, with a paired bootstrap. Used by the review when SCILIT_SEARCH=multi.
"""
from __future__ import annotations

import json
from pathlib import Path

from scilit.generation.llm import MODEL, ollama

N_SUB = 3
CACHE = Path("data/cache/subqueries.json")
SCHEMA = {"type": "object", "required": ["queries"], "properties": {
    "queries": {"type": "array", "minItems": N_SUB, "maxItems": N_SUB, "items": {"type": "string"}}}}
PROMPT = """You help search a library of English NLP research papers.

Research question: "{q}"

Write {n} short English search queries (5 to 12 words each) that together cover this question.
Each query targets ONE aspect: the core topic, the method or mechanism involved, and how it is
evaluated or compared. Use the technical terms researchers would use in paper titles and abstracts.
Do not answer the question."""


def _cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def subqueries(question: str, model: str = MODEL) -> list[str]:
    cache = _cache()
    key = f"{model}|{question.strip()}"
    if key not in cache:
        out = ollama(PROMPT.format(q=question, n=N_SUB), SCHEMA, model)
        cache[key] = [q.strip() for q in out.get("queries", []) if q.strip()][:N_SUB]
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache[key]


def multi_search(searcher, question: str, k: int = 10, rrf_k: int = 60, model: str = MODEL) -> list[dict]:
    """Paper-level results fused over the question and its sub-queries; each paper keeps the passage
    of its best-ranked appearance."""
    lists = [searcher.search(q, k=max(k, 20), method="hybrid_rerank", per_paper=1)
             for q in [question, *subqueries(question, model)]]
    score, best = {}, {}
    for results in lists:
        for r in results:
            pid = r["paper_id"]
            score[pid] = score.get(pid, 0.0) + 1.0 / (rrf_k + r["rank"])
            if pid not in best or r["rank"] < best[pid]["rank"]:
                best[pid] = r
    ranked = sorted(score, key=score.get, reverse=True)[:k]
    return [{**best[pid], "rank": i + 1, "score": round(score[pid], 4)} for i, pid in enumerate(ranked)]


if __name__ == "__main__":
    import sys
    from scilit.retrieval.search import Searcher
    q = " ".join(sys.argv[1:])
    print("sub-queries:", subqueries(q))
    for r in multi_search(Searcher(), q, k=8):
        print(f"{r['rank']}. {r['title']}")
