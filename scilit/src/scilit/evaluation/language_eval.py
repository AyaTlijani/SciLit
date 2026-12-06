"""
SciLit - evaluation/language_eval.py
Gold: transfer to French, Arabic and Tunisian (arabizi), and abstention by language.

Part 1 (no model): one table per language from the reports already written
  retrieval   Recall@10 / nDCG@10 of Bronze (lexicon + BM25), hybrid_rerank and multi-query, and the share of
              the English score each keeps ("transfer") - reports/retrieval_eval.md
  scope rule  Bronze out-of-scope rule per language: in-scope answered, out-of-scope refused, balanced
              accuracy - reports/bronze_eval.json
Part 2 (--abstention, Ollama + GPU): the FULL pipeline on out-of-scope questions of labels/scope_test.tsv
  (N everyday + N near-miss per language, the first ones of the file, never chosen by looking at results).
  The full pipeline abstains when no retrieved paper yields a verified claim (review.py, step 3). Each run is
  saved in data/eval_runs/scope_full/ and skipped if already there (resume after a stop).

Output: reports/language_eval.md, reports/language_eval.json
Usage : python -m scilit.evaluation.language_eval
        python -m scilit.evaluation.language_eval --abstention --n 5     # ~40 reviews, about 1 h 30
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

REP = Path("reports")
SCOPE = Path("labels/scope_test.tsv")
OUT = Path("data/eval_runs/scope_full")
LANGS = ["EN", "FR", "AR", "TN"]


def retrieval_table() -> dict:
    p = REP / "retrieval_eval.md"
    if not p.exists():
        return {}
    std = p.read_text(encoding="utf-8").split("## Condensed")[0]
    rows = {}
    for line in std.splitlines():
        m = re.match(r"\| (.+?) \| ([\d.]+) \| ([\d.]+) \| ([\d.]+) \|", line)
        if m:
            rows[m.group(1)] = {"recall10": float(m.group(2)), "mrr": float(m.group(3)), "ndcg10": float(m.group(4))}
    out = {}
    for lang in LANGS:
        sys = {"Bronze (lexicon + BM25)": f"bm25_lex ({lang}, Bronze)" if lang != "EN" else "bm25 (EN)",
               "hybrid_rerank": f"hybrid_rerank ({lang})", "multi-query": f"multi ({lang})"}
        out[lang] = {k: rows.get(v) for k, v in sys.items()}
    for lang in LANGS:
        for k, v in out[lang].items():
            en = out["EN"].get(k)
            if v and en:
                v["transfer_recall"] = round(v["recall10"] / en["recall10"], 2)
    return out


def scope_table() -> dict:
    p = REP / "bronze_eval.json"
    if not p.exists():
        return {}
    L = json.loads(p.read_text(encoding="utf-8"))["output"].get("by_lang", {})
    return {k: {x: v.get(x) for x in ("n", "answered", "out_n", "out_abstained", "out_by_kind", "scope_balanced_accuracy", "threshold")}
            for k, v in L.items()}


def abstention(n: int) -> dict:
    from scilit.generation.review import run_review
    from scilit.retrieval.search import Searcher
    rows = list(csv.DictReader(SCOPE.open(encoding="utf-8"), delimiter="\t"))
    pick = [r for r in rows if r["kind"] == "everyday"][:n] + [r for r in rows if r["kind"] == "near_miss"][:n]
    OUT.mkdir(parents=True, exist_ok=True)
    s = Searcher()
    res = {}
    for lang in LANGS:
        out = []
        for r in pick:
            f = OUT / f"{lang}_{r['sid']}.json"
            if f.exists():
                rv = json.loads(f.read_text(encoding="utf-8"))
            else:
                full = run_review(r[f"query_{lang.lower()}"], s)
                rv = {"sid": r["sid"], "kind": r["kind"], "query": full["query"], "abstained": full["abstained"],
                      "thin_evidence": full.get("thin_evidence"), "kept": sum(x["status"] == "supported" for x in full["sentences"]),
                      "papers_with_claims": full["coverage"]["papers_with_claims"]}
                f.write_text(json.dumps(rv, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"{lang} {r['sid']}: abstained={rv['abstained']}", flush=True)
            out.append(rv)
        res[lang] = {"n": len(out), "abstained": sum(x["abstained"] for x in out),
                     "by_kind": {k: f"{sum(x['abstained'] for x in out if x['kind'] == k)}/{sum(x['kind'] == k for x in out)}"
                                 for k in ("everyday", "near_miss")},
                     "answered_with_sentences": sum((not x["abstained"]) and x["kept"] > 0 for x in out)}
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--abstention", action="store_true", help="full pipeline on out-of-scope questions (Ollama, GPU)")
    ap.add_argument("--n", type=int, default=5, help="questions per kind (everyday, near-miss) and language")
    a = ap.parse_args()
    res = {"retrieval": retrieval_table(), "scope_bronze": scope_table()}
    prev = REP / "language_eval.json"
    if a.abstention:
        res["abstention_full"] = abstention(a.n)
    elif prev.exists():
        res["abstention_full"] = json.loads(prev.read_text(encoding="utf-8")).get("abstention_full")
    REP.mkdir(exist_ok=True)
    prev.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (REP / "language_eval.md").write_text(to_md(res), encoding="utf-8")
    print(f"-> {REP / 'language_eval.md'}")


def to_md(res: dict) -> str:
    md = ["# Transfer to French, Arabic, Tunisian and abstention by language (Gold)", ""]
    R = res["retrieval"]
    if R:
        md += ["## Retrieval (30 test questions, Recall@10; in brackets: share of the English score kept)", "",
               "| System | " + " | ".join(LANGS) + " |", "| --- |" + " --- |" * len(LANGS)]
        for sysname in ("Bronze (lexicon + BM25)", "hybrid_rerank", "multi-query"):
            cells = []
            for lang in LANGS:
                v = R[lang].get(sysname)
                cells.append("—" if not v else f"{v['recall10']:.3f}" + (f" ({v['transfer_recall']:.0%})" if lang != "EN" else ""))
            md.append(f"| {sysname} | " + " | ".join(cells) + " |")
        md += ["", "Bronze EN = plain BM25 (no translation needed). Source: `reports/retrieval_eval.md`.", ""]
    S = res["scope_bronze"]
    if S:
        md += ["## Out-of-scope rule (Bronze), per language", "", "| | " + " | ".join(S) + " |", "| --- |" + " --- |" * len(S),
               "| in-scope answered | " + " | ".join(f"{v['answered']}/{v['n']}" for v in S.values()) + " |",
               "| out-of-scope refused | " + " | ".join(f"{v['out_abstained']}/{v['out_n']}" for v in S.values()) + " |",
               "| balanced accuracy | " + " | ".join(str(v["scope_balanced_accuracy"]) for v in S.values()) + " |", ""]
    A = res.get("abstention_full")
    if A:
        md += ["## Full pipeline on out-of-scope questions (abstains when no paper yields a verified claim)", "",
               "| | " + " | ".join(A) + " |", "| --- |" + " --- |" * len(A),
               "| abstained | " + " | ".join(f"{v['abstained']}/{v['n']}" for v in A.values()) + " |",
               "| everyday refused | " + " | ".join(v["by_kind"]["everyday"] for v in A.values()) + " |",
               "| near-miss refused | " + " | ".join(v["by_kind"]["near_miss"] for v in A.values()) + " |",
               "| answered with kept sentences | " + " | ".join(str(v["answered_with_sentences"]) for v in A.values()) + " |", ""]
    else:
        md += ["Full-pipeline abstention: run `python -m scilit.evaluation.language_eval --abstention` (Ollama).", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
