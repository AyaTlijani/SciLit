"""
SciLit - evaluation/coverage_bias.py
Gold: coverage bias. Does the review reproduce the biases of the literature (popular, recent, ACL-venue
papers) or does it follow the evidence?

Stages compared, from the saved final runs (data/eval_runs/final_test, final_heldout), no model needed:
  corpus     the 1,109 structured papers (data/raw/articles.jsonl restricted to data/parsed/records.jsonl)
  relevant   papers labelled relevant or partly relevant for a test question (labels/qrels_chatgpt.tsv,
             LLM labels), counted once per (question, paper)
  retrieved  the 8 papers retrieved for each question (reading cards), once per (question, paper)
  verified   retrieved papers with at least one verified claim
  cited      papers cited by at least one KEPT sentence of the review (what the user sees)

Dimensions (bins fixed before looking at the results)
  source      how the paper entered the corpus: seed (41 hand-picked), keyword (OpenAlex search), snowball
              (cited by a seed)
  venue       ACL Anthology / ML-AI conferences / IR-web / speech-vision / arXiv only / other / none
  year        <=2017, 2018-2020, 2021-2022, 2023-2024, 2025+
  popularity  OpenAlex cited_by_count, quartiles of the corpus

Tests
  chi-square of each stage's distribution against the stage before it (retrieved vs corpus, cited vs
  retrieved), per dimension
  selection rate P(cited | retrieved) per popularity quartile, and Mann-Whitney U on cited_by_count of
  cited vs retrieved-not-cited papers: if the synthesis favoured popular papers, the cited ones would be
  more cited than the ones it left out
  recall by popularity quartile: P(retrieved | relevant), test questions only

Output: reports/coverage_bias.md, reports/coverage_bias.json
Usage : python -m scilit.evaluation.coverage_bias
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

RUNS, REP = Path("data/eval_runs"), Path("reports")
TAGS = ["final_test", "final_heldout"]
QRELS = Path("labels/qrels_chatgpt.tsv")
YEARS = [(0, 2017, "<=2017"), (2018, 2020, "2018-2020"), (2021, 2022, "2021-2022"), (2023, 2024, "2023-2024"),
         (2025, 9999, "2025+")]
VENUES = [("ACL Anthology", r"association for computational linguistics|empirical methods|\bacl\b|naacl|eacl|coling|"
                            r"lrec|language resources|computational linguistics|semeval|conll|lexical and computational|"
                            r"scholarly document|repl4nlp|natural language processing"),
          ("ML / AI conferences", r"neural information|learning representations|machine learning|aaai|artificial intelligence|ijcai"),
          ("IR / web", r"sigir|information retrieval|knowledge management|web conference|\bwww\b|wsdm|ecir"),
          ("speech / vision", r"acoustics|speech|interspeech|vision|pattern recognition|iccv|eccv|cvpr"),
          ("arXiv only", r"arxiv")]
DIMS = ["source", "venue", "year", "popularity"]


def venue_group(v: str | None) -> str:
    if not v:
        return "none"
    v = v.lower()
    return next((name for name, pat in VENUES if re.search(pat, v)), "other")


def year_group(y: int | None) -> str:
    return next((name for lo, hi, name in YEARS if y and lo <= y <= hi), "unknown")


def corpus() -> dict[str, dict]:
    ids = {json.loads(l)["paper_id"] for l in Path("data/parsed/records.jsonl").open(encoding="utf-8")}
    arts = [json.loads(l) for l in Path("data/raw/articles.jsonl").open(encoding="utf-8")]
    return {a["id"]: a for a in arts if a["id"] in ids}


def bins(papers: dict[str, dict]) -> tuple[dict[str, dict], list[float]]:
    cites = np.array([p.get("cited_by_count") or 0 for p in papers.values()])
    q = list(np.percentile(cites, [25, 50, 75]))
    names = [f"Q1 (<= {q[0]:.0f})", f"Q2 ({q[0]:.0f}-{q[1]:.0f}]", f"Q3 ({q[1]:.0f}-{q[2]:.0f}]", f"Q4 (> {q[2]:.0f})"]
    out = {}
    for pid, p in papers.items():
        c = p.get("cited_by_count") or 0
        src = next(iter(p.get("found_by", {}).values()), "keyword") if p.get("found_by") else "keyword"
        if "seed" in p.get("found_by", {}).values():
            src = "seed"
        out[pid] = {"source": src, "venue": venue_group(p.get("venue")), "year": year_group(p.get("arxiv_year") or p.get("year")),
                    "popularity": names[int(np.searchsorted(q, c, side="left"))], "cites": c}
    return out, q


def stages(B: dict) -> dict[str, list[str]]:
    """Each stage as a list of paper IDs, one entry per (question, paper)."""
    st = {"corpus": list(B)}
    st["relevant"] = [pid for qid, pid, g in csv.reader(QRELS.open(encoding="utf-8"), delimiter="\t")
                      if int(g) >= 1 and pid in B] if QRELS.exists() else []
    st["retrieved"], st["verified"], st["cited"] = [], [], []
    for tag in TAGS:
        for f in sorted((RUNS / tag).glob("[qh]*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            st["retrieved"] += [c["paper_id"] for c in r["cards"]]
            st["verified"] += list(dict.fromkeys(c["paper_id"] for c in r["claims"].values()))
            kept = {cid for s in r["sentences"] if s["status"] == "supported" for cid in s["cites"]}
            st["cited"] += list(dict.fromkeys(r["claims"][c]["paper_id"] for c in kept if c in r["claims"]))
    return st


def chi2(obs: Counter, ref: Counter) -> tuple[float, float]:
    """Goodness of fit of a stage's counts to the previous stage's proportions (bins with expected < 1 merged out)."""
    from scipy.stats import chisquare
    keys = [k for k in ref if ref[k]]
    n, m = sum(obs[k] for k in keys), sum(ref[k] for k in keys)
    exp = np.array([ref[k] / m * n for k in keys])
    o = np.array([obs[k] for k in keys], dtype=float)
    keep = exp >= 1
    if keep.sum() < 2:
        return float("nan"), float("nan")
    o, exp = o[keep], exp[keep] * o[keep].sum() / exp[keep].sum()
    s, p = chisquare(o, exp)
    return round(float(s), 2), round(float(p), 4)


def selection(B: dict, runs_tags: list[str]) -> dict:
    """Per retrieved (question, paper): cited by a kept sentence or not; P(cited | retrieved) per quartile;
    Mann-Whitney on cited_by_count; the same restricted to papers with a verified claim (the synthesis' choice)."""
    from scipy.stats import mannwhitneyu
    rows = []
    for tag in runs_tags:
        for f in sorted((RUNS / tag).glob("[qh]*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            kept = {r["claims"][c]["paper_id"] for s in r["sentences"] if s["status"] == "supported"
                    for c in s["cites"] if c in r["claims"]}
            verified = {c["paper_id"] for c in r["claims"].values()}
            rows += [(c["paper_id"], rank, c["paper_id"] in verified, c["paper_id"] in kept)
                     for rank, c in enumerate(r["cards"], 1) if c["paper_id"] in B]
    out = {"by_quartile": {}, "by_rank": {}}
    for qn in sorted({B[p]["popularity"] for p, *_ in rows}):
        sub = [x for x in rows if B[x[0]]["popularity"] == qn]
        ver = [x for x in sub if x[2]]
        out["by_quartile"][qn] = {"retrieved": len(sub), "cited": sum(x[3] for x in sub),
                                  "p_cited": round(sum(x[3] for x in sub) / len(sub), 3),
                                  "verified": len(ver), "p_cited_given_verified": round(sum(x[3] for x in ver) / len(ver), 3) if ver else None}
    for lo, hi in ((1, 4), (5, 8)):
        sub = [x for x in rows if lo <= x[1] <= hi]
        out["by_rank"][f"ranks {lo}-{hi}"] = round(sum(x[3] for x in sub) / len(sub), 3) if sub else None
    for name, pool in (("all_retrieved", rows), ("verified_only", [x for x in rows if x[2]])):
        a = [B[x[0]]["cites"] for x in pool if x[3]]
        b = [B[x[0]]["cites"] for x in pool if not x[3]]
        if a and b:
            u, p = mannwhitneyu(a, b, alternative="two-sided")
            out[name] = {"n_cited": len(a), "n_not_cited": len(b), "median_cites_cited": float(np.median(a)),
                         "median_cites_not_cited": float(np.median(b)), "U": float(u), "p": round(float(p), 4)}
    return out


def recall_by_quartile(B: dict) -> dict:
    """P(retrieved in the 8 | labelled relevant), test questions only."""
    if not QRELS.exists() or not (RUNS / "final_test").exists():
        return {}
    rel = {}
    for qid, pid, g in csv.reader(QRELS.open(encoding="utf-8"), delimiter="\t"):
        if int(g) >= 1 and pid in B:
            rel.setdefault(qid, set()).add(pid)
    got = {}
    for f in sorted((RUNS / "final_test").glob("q*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        got[r["qid"]] = {c["paper_id"] for c in r["cards"]}
    out = {}
    for qn in sorted({v["popularity"] for v in B.values()}):
        pairs = [(q, p) for q, ps in rel.items() for p in ps if B[p]["popularity"] == qn and q in got]
        out[qn] = {"relevant": len(pairs), "retrieved": sum(p in got[q] for q, p in pairs),
                   "recall": round(sum(p in got[q] for q, p in pairs) / len(pairs), 3) if pairs else None}
    from scipy.stats import chi2_contingency
    table = [[v["retrieved"], v["relevant"] - v["retrieved"]] for v in out.values() if v["relevant"]]
    if len(table) >= 2:
        c, p, *_ = chi2_contingency(table)
        out["_test"] = {"chi2": round(float(c), 2), "p": round(float(p), 4)}
    return out


def main() -> None:
    papers = corpus()
    B, q = bins(papers)
    st = stages(B)
    dist = {d: {s: Counter(B[p][d] for p in ids) for s, ids in st.items()} for d in DIMS}
    tests = {d: {"retrieved vs corpus": chi2(dist[d]["retrieved"], dist[d]["corpus"]),
                 "cited vs retrieved": chi2(dist[d]["cited"], dist[d]["retrieved"]),
                 "retrieved vs relevant": chi2(dist[d]["retrieved"], dist[d]["relevant"]) if st["relevant"] else None}
             for d in DIMS}
    med = {s: float(np.median([B[p]["cites"] for p in ids])) if ids else None for s, ids in st.items()}
    sel = selection(B, TAGS)
    rec = recall_by_quartile(B)
    res = {"quartiles": q, "n": {s: len(v) for s, v in st.items()}, "median_cites": med,
           "distributions": {d: {s: dict(c) for s, c in v.items()} for d, v in dist.items()},
           "chi2": tests, "selection": sel, "recall_by_popularity": rec}
    REP.mkdir(exist_ok=True)
    (REP / "coverage_bias.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (REP / "coverage_bias.md").write_text(to_md(res, st), encoding="utf-8")
    print(f"-> {REP / 'coverage_bias.md'}")


def to_md(res: dict, st: dict) -> str:
    S = list(st)
    md = ["# Coverage bias (Gold)", "",
          "Does the review reproduce the citation bias of the literature? Each stage counts one entry per "
          "(question, paper); test and held-out final runs (42 questions). Relevant = ChatGPT labels (LLM), test questions only.", "",
          "| Stage | " + " | ".join(S) + " |", "| --- |" + " --- |" * len(S),
          "| entries | " + " | ".join(str(res["n"][s]) for s in S) + " |",
          "| median cited_by_count | " + " | ".join(str(res["median_cites"][s]) for s in S) + " |", ""]
    for d, by in res["distributions"].items():
        keys = sorted({k for c in by.values() for k in c})
        md += [f"## {d.capitalize()} (share of each stage)", "", "| | " + " | ".join(S) + " |", "| --- |" + " --- |" * len(S)]
        for k in keys:
            md.append(f"| {k} | " + " | ".join(f"{by[s].get(k, 0) / max(1, res['n'][s]):.2f}" for s in S) + " |")
        t = res["chi2"][d]
        md += ["", "Chi-square goodness of fit: " + "; ".join(f"{k}: chi2 = {v[0]}, p = {v[1]}" for k, v in t.items() if v), ""]
    sel = res["selection"]
    md += ["## Does the synthesis favour popular papers?", "",
           "| Popularity quartile | Retrieved | Cited | P(cited given retrieved) | With a verified claim | P(cited given verified) |",
           "| --- | --- | --- | --- | --- | --- |"]
    md += [f"| {k} | {v['retrieved']} | {v['cited']} | {v['p_cited']} | {v['verified']} | {v['p_cited_given_verified']} |"
           for k, v in sel["by_quartile"].items()]
    md += ["", "P(cited given retrieved) by retrieval rank: " + ", ".join(f"{k}: {v}" for k, v in sel["by_rank"].items()), ""]
    for name in ("all_retrieved", "verified_only"):
        if name in sel:
            v = sel[name]
            md.append(f"- Mann-Whitney U, cited_by_count of cited vs not cited ({name.replace('_', ' ')}): median "
                      f"{v['median_cites_cited']} vs {v['median_cites_not_cited']} (n = {v['n_cited']} / {v['n_not_cited']}), p = {v['p']}")
    if res["recall_by_popularity"]:
        md += ["", "## Does retrieval favour popular papers?", "", "| Popularity quartile | Relevant pairs | Retrieved | Recall in the 8 |",
               "| --- | --- | --- | --- |"]
        md += [f"| {k} | {v['relevant']} | {v['retrieved']} | {v['recall']} |" for k, v in res["recall_by_popularity"].items()
               if not k.startswith("_")]
        t = res["recall_by_popularity"].get("_test")
        if t:
            md += ["", f"Chi-square test of independence (retrieved or not x quartile): chi2 = {t['chi2']}, p = {t['p']}"]
    md += ["", "## Reading", "",
           "- The corpus itself is built from OpenAlex keyword search plus the citation snowball of 41 seed papers: "
           "its own bias (English, open access, PDF available) is described in `docs/data_card.md`; this report measures "
           "what the system adds on top of it.",
           "- A p-value below 0.05 for 'cited vs retrieved' on a dimension means the synthesis selects papers "
           "unevenly on it; the popularity table says in which direction.", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
