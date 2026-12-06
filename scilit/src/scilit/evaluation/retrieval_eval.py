"""
SciLit - evaluation/retrieval_eval.py
Part 12a: retrieval scores on the 30 test queries, against the relevance labels.

Metrics (per query, then averaged):
  recall@10  share of the query's relevant papers (grade 2) found in the top 10
  MRR        1 / rank of the first relevant paper (grade 2)
  nDCG@10    graded: rewards grade-2 papers high up, grade-1 papers less (gains 2 and 1)
Unjudged papers count as not relevant (standard with pooling). Two safeguards against that bias:
  - the ablation runs' unjudged papers are judged too (judge.py extend -> qrels_chatgpt_extra.tsv)
  - "condensed" scores (Sakai, 2007): every ranking is scored after removing unjudged papers, so no
    system is penalised for papers nobody judged. A conclusion that holds in both tables is robust.

Comparisons (ablations):
  methods   bm25 | dense | hybrid | hybrid_rerank           (English queries)
  language  hybrid_rerank on the French, Arabic and Tunisian versions (multilingual BGE-M3), and the
            Bronze lexicon + BM25 on the same versions (labels/queries_multi.tsv)
  chunking  structure-aware vs fixed-size chunks vs fixed-size + title, BM25 (separates the effect
            of the boundaries from the effect of the header)
Paired bootstrap over queries (10,000 resamples): hybrid_rerank vs bm25 on nDCG@10.

Second label set (--labels claude): labels/qrels_claude.tsv, the same pool judged blind by Claude (LLM labels,
declared). Report: reports/retrieval_eval_claude.md. Claude agrees with the human labels more than ChatGPT does
and grades fewer papers as relevant (reports/agreement.md), so it is a stricter measurement; papers outside the
original pool are unjudged under it, so read its condensed table too.

Usage: python -m scilit.evaluation.retrieval_eval [--qrels labels/qrels_chatgpt.tsv]
       python -m scilit.evaluation.retrieval_eval --labels claude [--multi]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from scilit.evaluation.judge import ABLATIONS, EXTRA

CLAUDE = Path("labels/qrels_claude.tsv")


def load_qrels(path: str) -> dict:
    q: dict = {}
    for f in ((Path(path),) if Path(path) == CLAUDE else (Path(path), EXTRA)):
        if f.exists():
            for qid, pid, g in csv.reader(f.open(encoding="utf-8"), delimiter="\t"):
                q.setdefault(qid, {})[pid] = int(g)
    return q


def scores(ranked: list[str], rel: dict) -> tuple[float, float, float]:
    relevant = {p for p, g in rel.items() if g == 2}
    top = ranked[:10]
    recall = len(relevant & set(top)) / len(relevant) if relevant else 0.0
    mrr = next((1 / i for i, p in enumerate(ranked, 1) if p in relevant), 0.0)
    dcg = sum(rel.get(p, 0) / math.log2(i + 1) for i, p in enumerate(top, 1))
    ideal = sorted(rel.values(), reverse=True)[:10]
    idcg = sum(g / math.log2(i + 1) for i, g in enumerate(ideal, 1))
    return recall, mrr, dcg / idcg if idcg else 0.0


def run(searcher, qs, qrels, method: str, field: str = "query_en", condensed: bool = False) -> np.ndarray:
    rows = []
    for q in qs:
        rel = qrels.get(q["qid"], {})
        ranked = [r["paper_id"] for r in searcher.search(q[field], k=40 if condensed else 20, method=method)]
        if condensed:
            ranked = [p for p in ranked if p in rel][:20]
        rows.append(scores(ranked, rel))
    return np.array(rows)


def bootstrap(a: np.ndarray, b: np.ndarray, n: int = 10000) -> float:
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(a), (n, len(a)))
    return float((a[idx].mean(1) <= b[idx].mean(1)).mean())


def main() -> None:
    from scilit.retrieval.search import Searcher
    ap = argparse.ArgumentParser()
    ap.add_argument("--qrels", default="labels/qrels_chatgpt.tsv")
    ap.add_argument("--labels", choices=["chatgpt", "claude"], default="chatgpt",
                    help="claude = labels/qrels_claude.tsv (overrides --qrels), report retrieval_eval_claude.md")
    ap.add_argument("--multi", action="store_true", help="also the multi-query search (needs Ollama)")
    args = ap.parse_args()
    if args.labels == "claude":
        args.qrels = str(CLAUDE)
    suffix = "_claude" if args.labels == "claude" else ""
    from scilit.evaluation.bronze_eval import all_queries
    qs, qrels = all_queries(), load_qrels(args.qrels)  # EN, FR + AR, Tunisian versions
    searchers = {"structure": Searcher()}
    systems = [(f"{m} (EN)", "structure", m, "query_en") for m in ["bm25", "dense", "hybrid", "hybrid_rerank"]]
    if args.labels == "chatgpt":
        systems += ABLATIONS                      # judged with ChatGPT only (judge.py extend)
    else:
        systems += ABLATIONS[:1]                  # French queries: same index, scored on the Claude pool labels
    if all(q.get("query_ar") for q in qs):
        systems += [(f"{m} ({lang})", "structure", m, f"query_{lang.lower()}")
                    for lang in ("AR", "TN") for m in ("hybrid_rerank",)]
        systems += [(f"bm25_lex ({lang}, Bronze)", "structure", "bm25_lex", f"query_{lang.lower()}")
                    for lang in ("FR", "AR", "TN")]
    if args.multi:
        systems += [(f"multi ({lang})", "structure", "multi", f"query_{lang.lower()}") for lang in ("EN", "FR", "AR", "TN")]
    tables = {False: [], True: []}
    per_query = {}
    for name, mode, method, field in systems:
        if not Path(f"data/index/{mode}/bm25.pkl").exists():
            continue
        searchers.setdefault(mode, Searcher(mode=mode))
        for condensed in (False, True):
            r = run(searchers[mode], qs, qrels, method, field, condensed)
            tables[condensed].append((name, *r.mean(0)))
            if not condensed:
                per_query[name] = r
        print(tables[False][-1], flush=True)
    p = bootstrap(per_query["hybrid_rerank (EN)"][:, 2], per_query["bm25 (EN)"][:, 2])
    extra = sum(1 for _ in EXTRA.open(encoding="utf-8")) if EXTRA.exists() else 0
    head = ["| System | Recall@10 | MRR | nDCG@10 |", "| --- | --- | --- | --- |"]
    row = lambda t: [f"| {n} | {a:.3f} | {b:.3f} | {c:.3f} |" for n, a, b, c in t]
    if args.labels == "claude":
        extra = 0
    lines = ["# Retrieval evaluation (Part 12a)", "",
             f"{len(qs)} test queries · labels: `{args.qrels}`"
             + (f" + {extra} extra judgments of the ablation runs" if extra else ""), "",
             "## Standard (unjudged = not relevant)", "", *head, *row(tables[False]), "",
             "## Condensed (unjudged papers removed before scoring, Sakai 2007)", "", *head, *row(tables[True]), "",
             f"Paired bootstrap (10,000 resamples over queries), hybrid_rerank vs bm25 on nDCG@10: p = {p:.4f}"]
    if "multi (EN)" in per_query:
        for col, name in ((0, "Recall@10"), (2, "nDCG@10")):
            pm = bootstrap(per_query["multi (EN)"][:, col], per_query["hybrid_rerank (EN)"][:, col])
            lines.append(f"Paired bootstrap, multi vs hybrid_rerank (EN) on {name}: p = {pm:.4f}")
    if "multi (EN)" in per_query:
        for lang in ("FR", "AR", "TN"):
            if f"multi ({lang})" in per_query and f"hybrid_rerank ({lang})" in per_query:
                pm = bootstrap(per_query[f"multi ({lang})"][:, 0], per_query[f"hybrid_rerank ({lang})"][:, 0])
                lines.append(f"Paired bootstrap, multi vs hybrid_rerank ({lang}) on Recall@10: p = {pm:.4f}")
    Path(f"reports/retrieval_eval{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    Path(f"reports/retrieval_per_query{suffix}.json").write_text(json.dumps({k: v.tolist() for k, v in per_query.items()}), encoding="utf-8")
    print("\n".join(lines[4:]))


if __name__ == "__main__":
    main()
