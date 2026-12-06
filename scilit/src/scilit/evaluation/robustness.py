"""
SciLit - evaluation/robustness.py
Gold: invariance (INV) tests of retrieval. A question asked in other words, or with typos, should find
the same papers (Ribeiro et al., 2020, CheckList: an INV test expects the output NOT to change).

Perturbations of the 30 test questions
  paraphrase  one rewording per question, meaning kept (labels/robustness/paraphrases.tsv; written by
              Claude, declared in AI_USAGE.md, checked by a person for meaning before use)
  typo1/typo3 1 or 3 character errors (swap, deletion, duplication, neighbouring key) in words of 4+
              letters, seed 0 (rule-based, reproducible)
  case        all lower case, punctuation removed (what a user types quickly)
Metrics, per search method, against the original question
  overlap@10  share of the original top-10 papers still in the top 10 (1 = invariant)
  Recall@10 / nDCG@10 with the same labels as Part 12a (labels/qrels_chatgpt.tsv), and their drop
  paired bootstrap on nDCG@10, perturbed vs original (10,000 resamples over questions)
BM25 runs on CPU; dense / hybrid / hybrid_rerank need the BGE-M3 index and the reranker (GPU advised).

Output: reports/robustness.md, reports/robustness.json
Usage : python -m scilit.evaluation.robustness                  # every method
        python -m scilit.evaluation.robustness --methods bm25   # CPU only
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from pathlib import Path

import numpy as np

from scilit.evaluation.retrieval_eval import load_qrels, scores

PARA = Path("labels/robustness/paraphrases.tsv")
REP = Path("reports")
METHODS = ["bm25", "dense", "hybrid", "hybrid_rerank"]
KEYS = "qwertyuiop asdfghjkl zxcvbnm".split()
SEED = 0


def neighbour(c: str, rng: random.Random) -> str:
    for row in KEYS:
        i = row.find(c.lower())
        if i >= 0:
            j = min(len(row) - 1, max(0, i + rng.choice([-1, 1])))
            return row[j]
    return c


def typo(text: str, n: int, rng: random.Random) -> str:
    words = text.split()
    idx = [i for i, w in enumerate(words) if len(re.sub(r"\W", "", w)) >= 4]
    for i in rng.sample(idx, min(n, len(idx))):
        w = words[i]
        letters = [k for k, ch in enumerate(w) if ch.isalpha()]
        k = rng.choice(letters[1:-1] or letters)
        op = rng.choice(["swap", "delete", "double", "key"])
        if op == "swap" and k + 1 < len(w) and w[k + 1].isalpha():
            w = w[:k] + w[k + 1] + w[k] + w[k + 2:]
        elif op == "delete":
            w = w[:k] + w[k + 1:]
        elif op == "double":
            w = w[:k] + w[k] + w[k:]
        else:
            w = w[:k] + neighbour(w[k], rng) + w[k + 1:]
        words[i] = w
    return " ".join(words)


def variants(qs: list[dict]) -> dict[str, dict[str, str]]:
    rng = random.Random(SEED)
    para = {r["qid"]: r["paraphrase_en"] for r in csv.DictReader(PARA.open(encoding="utf-8"), delimiter="\t")} if PARA.exists() else {}
    out = {"original": {q["qid"]: q["query_en"] for q in qs}}
    if para:
        out["paraphrase"] = {q["qid"]: para[q["qid"]] for q in qs if q["qid"] in para}
    out["typo1"] = {q["qid"]: typo(q["query_en"], 1, rng) for q in qs}
    out["typo3"] = {q["qid"]: typo(q["query_en"], 3, rng) for q in qs}
    out["case"] = {q["qid"]: re.sub(r"[^\w\s\-]", "", q["query_en"].lower()) for q in qs}
    return out


def bootstrap_drop(a: np.ndarray, b: np.ndarray, n: int = 10000) -> float:
    """Two-sided p-value of mean(b - a) = 0, b = perturbed, a = original."""
    d = b - a
    if not d.any():
        return 1.0
    rng = np.random.default_rng(0)
    m = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return float(min(1.0, 2 * min((m <= 0).mean(), (m >= 0).mean())))


def main() -> None:
    from scilit.evaluation.judge import queries
    from scilit.retrieval.search import Searcher
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=METHODS, choices=METHODS)
    a = ap.parse_args()
    qs, qrels = queries(), load_qrels("labels/qrels_chatgpt.tsv")
    V = variants(qs)
    s = Searcher()
    res = {"variants": V, "methods": {}}
    for m in a.methods:
        top = {v: {qid: [r["paper_id"] for r in s.search(text, k=20, method=m)] for qid, text in V[v].items()} for v in V}
        out = {}
        base = np.array([scores(top["original"][q["qid"]], qrels.get(q["qid"], {})) for q in qs])
        for v in V:
            qids = [q["qid"] for q in qs if q["qid"] in V[v]]
            sc = np.array([scores(top[v][qid], qrels.get(qid, {})) for qid in qids])
            b = np.array([base[i] for i, q in enumerate(qs) if q["qid"] in V[v]])
            ov = [len(set(top[v][qid][:10]) & set(top["original"][qid][:10])) / 10 for qid in qids]
            out[v] = {"n": len(qids), "overlap10": round(float(np.mean(ov)), 3), "overlap10_min": round(float(np.min(ov)), 2),
                      "recall10": round(float(sc[:, 0].mean()), 3), "ndcg10": round(float(sc[:, 2].mean()), 3),
                      "delta_recall10": round(float(sc[:, 0].mean() - b[:, 0].mean()), 3),
                      "delta_ndcg10": round(float(sc[:, 2].mean() - b[:, 2].mean()), 3),
                      "p_ndcg": round(bootstrap_drop(b[:, 2], sc[:, 2]), 4) if v != "original" else None}
        res["methods"][m] = out
        print(m, {v: (o["overlap10"], o["delta_ndcg10"]) for v, o in out.items()}, flush=True)
    REP.mkdir(exist_ok=True)
    (REP / "robustness.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (REP / "robustness.md").write_text(to_md(res), encoding="utf-8")
    print(f"-> {REP / 'robustness.md'}")


def to_md(res: dict) -> str:
    md = ["# Robustness: invariance tests of retrieval (Gold)", "",
          "30 test questions; each perturbation should leave the results unchanged (INV). overlap@10 = share of the original "
          "top-10 papers still in the top 10. Labels: ChatGPT (LLM labels). p = paired bootstrap on nDCG@10, perturbed vs original.", "",
          "| Method | Perturbation | overlap@10 (mean / min) | Recall@10 | Δ Recall@10 | nDCG@10 | Δ nDCG@10 | p |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for m, out in res["methods"].items():
        for v, o in out.items():
            md.append(f"| {m} | {v} | {o['overlap10']} / {o['overlap10_min']} | {o['recall10']} | {o['delta_recall10']:+.3f} | "
                      f"{o['ndcg10']} | {o['delta_ndcg10']:+.3f} | {o['p_ndcg'] if o['p_ndcg'] is not None else '—'} |")
    md += ["", "Caveat: the labels were pooled from the ORIGINAL questions, so a paper that only a perturbed question finds is "
           "unjudged and counted as not relevant; the Δ columns are an upper bound on the loss, overlap@10 needs no label.",
           "", "Examples of perturbed questions (q01):", ""]
    md += [f"- {v}: {qs.get('q01', '')}" for v, qs in res["variants"].items()]
    md += ["", "Paraphrases: written by Claude, declared in `AI_USAGE.md`; typos and case: rule-based, seed 0.", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
