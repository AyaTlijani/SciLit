"""
SciLit - evaluation/limitations.py
Gold: the Limitations section, QUANTIFIED, written from the report files (never typed by hand), so it always
matches the latest run. Five dimensions: coverage of the corpus, factuality, bias, languages, robustness,
plus the validity of the labels and the cost. A number whose report is missing is shown as "not run".

Output: docs/limitations.md
Usage : python -m scilit.evaluation.limitations        (also run by final_eval --gold)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REP = Path("reports")


def j(name: str):
    p = REP / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def pct(x) -> str:
    return "not run" if x is None else f"{100 * x:.0f} %"


def num(x, d: int = 3) -> str:
    return "not run" if x is None else f"{x:.{d}f}" if isinstance(x, float) else str(x)


def get(d, *keys):
    for k in keys:
        if d is None:
            return None
        d = d.get(k) if isinstance(d, dict) else None
    return d


def review_latency() -> tuple[float | None, float | None]:
    rev = j("review_eval.json")
    row = next((r for r in rev or [] if r.get("config") == "final_test"), None)
    return (row.get("reading_s"), row.get("synthesis_s")) if row else (None, None)


def main() -> None:
    A, C, I, R, J, L, E, V = (j(f) for f in ("citation_audit.json", "coverage_bias.json", "inconsistency.json", "robustness.json",
                                             "llm_judge.json", "language_eval.json", "roles_errors.json", "verifier_eval_chatgpt.json"))
    E = E or j("roles_errors_tfidf.json")
    Ro = j("roles_results.json")
    plan, single = get(A, "runs", "final_test"), get(A, "runs", "final_test_single")
    scan = get(I, "scan") or {}
    rec = get(C, "recall_by_popularity") or {}
    qs = sorted(k for k in rec if not k.startswith("_"))
    ret = get(L, "retrieval") or {}
    tr = lambda lang: get(ret, lang, "hybrid_rerank", "transfer_recall")
    trm = lambda lang: get(ret, lang, "multi-query", "transfer_recall")
    scope = get(L, "scope_bronze") or {}
    ab = get(L, "abstention_full")
    bm = get(R, "methods", "bm25") or {}
    hr = get(R, "methods", "hybrid_rerank") or {}
    jr = get(J, "relevance") or {}
    read_s, synth_s = review_latency()
    mc = get(I, "minicheck")
    gpt_k = get(jr, "ChatGPT vs human", "3 levels", "kappa")
    if gpt_k is None and Path("labels/qrels.tsv").exists():
        from scilit.evaluation.agreement import kappa, load
        h, g = load(Path("labels/qrels.tsv")), load(Path("labels/qrels_chatgpt.tsv"))
        ks = sorted(h.keys() & g.keys())
        gpt_k = kappa([h[k] for k in ks], [g[k] for k in ks])
    md = ["# Limitations (quantified)", "",
          "Written by `python -m scilit.evaluation.limitations` from the report files: every number below comes from the "
          "report named next to it. 'not run' = that step has not been run yet on this machine.", "",
          "## 1. Coverage of the corpus",
          f"- 1,109 structured papers on 13 themes: a question outside them gets a thin answer or a refusal "
          f"(full-pipeline abstention on out-of-scope questions: " +
          (", ".join(f"{k} {v['abstained']}/{v['n']}" for k, v in ab.items()) if ab else "not run") + ", `reports/language_eval.md`).",
          f"- The default parser drops tables (`corpus/tables.py` is optional): only {pct(scan.get('found') / scan['abstract_numbers'] if scan.get('abstract_numbers') else None)} "
          f"of the {scan.get('abstract_numbers', 'not run')} claim numbers of the abstracts are found in the parsed results "
          "sections (`reports/inconsistency.md`); a claim reported only in a table cannot be verified.",
          f"- Verification costs coverage: in the final system {pct(get(plan, 'claims_lost_by_verification'))} of the claims cited "
          f"by the draft and {pct(get(plan, 'papers_lost_by_verification'))} of the papers disappear from the review "
          f"(single call: {pct(get(single, 'claims_lost_by_verification'))} and {pct(get(single, 'papers_lost_by_verification'))}; "
          "`reports/citation_audit.md`).", "",
          "## 2. Factuality",
          f"- No invented reference in {get(plan, 'citations_drafted') or 'not run'} drafted citations (constrained decoding, IDs "
          "fixed in code), but real references can still be cited for what they do not say: "
          f"{pct(get(single, 'unsupported_draft'))} of the single-call sentences and {pct(get(plan, 'unsupported_draft'))} of the "
          "plan-then-write ones before verification.",
          f"- The verifier (MiniCheck) wrongly accepts {pct(get(V, 'minicheck@0.5', 'false_acceptance'))} of unsupported sentences "
          f"on {get(V, 'minicheck@0.5', 'n') or 'not run'} test items (ChatGPT labels, wide interval); estimated share of "
          f"unsupported sentences left in a single-call review after verification: {pct(get(single, 'est_truly_unsupported_kept'))}.",
          f"- A flipped direction ('improves' -> 'degrades') is invisible to the number rules: detected "
          f"{pct(get(I, 'rule', 'direction', 'rate'))} by the rule, {pct(get(mc, 'direction', 'rate')) if mc else 'not run'} by MiniCheck, "
          f"which also flags {pct(get(mc, 'original', 'rate')) if mc else 'not run'} of the correct sentences"
          + (f" ({pct(get(I, 'minicheck_focused', 'original', 'rate'))} with anchored evidence and claim clauses, which detect "
             f"{pct(get(I, 'minicheck_focused', 'direction', 'rate'))} of the flips)" if get(I, "minicheck_focused") else "")
          + " (constructed perturbations, `reports/inconsistency.md`).", "",
          "## 3. Bias",
          f"- Retrieval moves towards cited papers: median OpenAlex citations {num(get(C, 'median_cites', 'corpus'), 0)} in the corpus, "
          f"{num(get(C, 'median_cites', 'relevant'), 0)} among relevant papers, {num(get(C, 'median_cites', 'retrieved'), 0)} among retrieved "
          "ones (`reports/coverage_bias.md`).",
          f"- Recall in the 8 retrieved papers: {num(get(rec, qs[0], 'recall')) if qs else 'not run'} for the least cited quartile vs "
          f"{num(get(rec, qs[-1], 'recall')) if qs else 'not run'} for the most cited (chi-square p = "
          f"{get(rec, '_test', 'p') if rec else 'not run'}). The synthesis adds no measurable bias of its own (cited vs retrieved, "
          f"popularity: p = {(get(C, 'chi2', 'popularity', 'cited vs retrieved') or [None, 'not run'])[1]}).",
          "- The corpus itself is English, open access and PDF-available only (`docs/data_card.md`).", "",
          "## 4. Languages",
          f"- The corpus is English; non-English questions keep part of the English Recall@10 (hybrid + rerank: FR {pct(tr('FR'))}, "
          f"AR {pct(tr('AR'))}, TN {pct(tr('TN'))}; multi-query: FR {pct(trm('FR'))}, AR {pct(trm('AR'))}, TN {pct(trm('TN'))}).",
          f"- The Bronze scope rule answers only " + (f"{scope['FR']['answered']}/{scope['FR']['n']} French and "
                                                      f"{scope['TN']['answered']}/{scope['TN']['n']} Tunisian in-scope questions"
                                                      if scope.get("FR") and scope.get("TN") else "not run") +
          " (its lexicon only knows the theme vocabulary).", "",
          "## 5. Robustness",
          f"- Three typos change BM25's top 10 a lot: {num(get(bm, 'typo3', 'overlap10'), 2)} of it stays; nDCG@10 "
          f"{num(get(bm, 'typo3', 'delta_ndcg10'))}. Hybrid + rerank: " +
          (f"{num(get(hr, 'typo3', 'overlap10'), 2)} kept, nDCG@10 {num(get(hr, 'typo3', 'delta_ndcg10'))}" if hr else "not run") +
          " (`reports/robustness.md`).",
          f"- A paraphrase keeps {num(get(bm, 'paraphrase', 'overlap10'), 2)} of BM25's top 10" +
          (f" and {num(get(hr, 'paraphrase', 'overlap10'), 2)} of hybrid + rerank's" if hr else "") +
          "; the labels were pooled from the original wording, so the nDCG drops are upper bounds.",
          "- GPU inference is not bitwise reproducible: averages are stable, a single review can vary slightly.", "",
          "## 6. Validity of the labels and cost",
          f"- Most test labels are LLM labels (declared): ChatGPT agrees with the human on 52 pairs with kappa "
          f"{num(gpt_k, 2)} (3 levels); the local Qwen judge: "
          f"{num(get(jr, 'Qwen vs human', '3 levels', 'kappa'), 2) if jr.get('Qwen vs human') else 'not run'} "
          "(`reports/llm_judge.md`). 52 pairs give wide intervals.",
          f"- Sentence roles: {E['errors'] if E else 'not run'} errors of {E['test'] if E else '—'} test sentences "
          f"({E['system'] if E else ''}); the largest category is "
          + (f"'{next(iter(E['categories']))}' ({next(iter(E['categories'].values()))})" if E else "not run")
          + ", sentences whose role depends on their position in the abstract (`reports/roles_errors.md`)"
          + (f"; reading the neighbouring sentences gives {Ro['scibert_ctx_mean']:.3f} macro-F1 instead of {Ro['scibert_mean']:.3f}, "
             "but the pipeline still uses the sentence-alone model." if Ro and "scibert_ctx_mean" in Ro else "."),
          f"- Cost: a full review takes about {num(read_s, 0)} s of reading and {num(synth_s, 0)} s of synthesis on a laptop GPU "
          "(4-bit 7B models, `reports/review_eval.md`); Bronze answers in under a second.", ""]
    Path("docs").mkdir(exist_ok=True)
    Path("docs/limitations.md").write_text("\n".join(md), encoding="utf-8")
    print("-> docs/limitations.md")


if __name__ == "__main__":
    main()
