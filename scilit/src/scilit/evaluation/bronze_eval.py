"""
SciLit - evaluation/bronze_eval.py
Bronze review: every classical component, measured on the frozen test set against a trivial
baseline, plus the error analysis. No neural model is loaded.

  Lot D  retrieval        BM25 vs random ranking (30 test queries): Recall@10, MRR, nDCG@10,
                          English and French versions of the same queries
  Lot B  sections         heading rules (parse_pdf.section_type + inheritance) vs majority class,
                          macro-F1 on labelled headings, dev and test papers separately
  Lot B  claims           cue patterns (roles.RULES) vs majority class, macro-F1, CSAbstruct dev and test
                          (deduplicated splits)
  Lot C  representations  TF-IDF word 1-2 grams + logistic regression on the same data
  Lot D  output           the Bronze pipeline (BM25 + template review, review.run_review bronze=True) on the
                          30 test queries: rate of references that exist (paper in the corpus AND quoted
                          sentence present word for word in that paper), precision@8 of the papers it
                          reads, latency; out-of-scope test questions: abstention rate
  errors                  categorised errors of the three rule/BM25 components -> reports/bronze_errors.csv;
                          categories come from what the rule did (which cue fired, which words matched),
                          so they are reproducible
  scope rule              out-of-scope questions: the Bronze pipeline abstains when even its best passage
                          covers too little of the question (IDF-weighted share of the query words,
                          Searcher.coverage). The threshold is chosen on labels/dev_scope.tsv (12 in-scope,
                          12 out-of-scope questions, never the test set) by tune-scope, and reported on test,
                          per language: the 30 test questions must be answered, the 30 out-of-scope ones of
                          labels/scope_test.tsv must not (15 everyday questions, 15 near misses from other
                          sciences, written before any scoring; 5 legacy ones if the file is missing)
  freeze                  SHA-256 and first commit date of the frozen test files

Usage
  python -m scilit.evaluation.bronze_eval sections-export   # sample headings -> labels/sections/headings.csv
  python -m scilit.evaluation.bronze_eval tune-scope         # scope threshold on dev -> configs/bronze.json
  python -m scilit.evaluation.bronze_eval run                # everything -> reports/bronze_eval.md / .json
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import statistics as st
import time
from collections import Counter
from pathlib import Path

import numpy as np

SDIR = Path("labels/sections")
DEV_SCOPE = Path("labels/dev_scope.tsv")
DEV_SCOPE_MULTI = Path("labels/dev_scope_multi.tsv")
SCOPE_TEST = Path("labels/scope_test.tsv")
OUT_OF_SCOPE = ["Quelle est la recette du couscous ?", "Who won the 2018 FIFA World Cup?",
                "Best price for a used car in Tunis", "kifech nesta3mel el machine à laver",
                "How do I bake sourdough bread at home?"]
SECTION_LABELS = ["abstract", "introduction", "related_work", "method", "experiments", "results", "discussion",
                  "conclusion", "limitations", "ethics", "acknowledgements", "references", "appendix", "other"]
N_HEADINGS = 75                     # per split (dev, test)


def macro(gold, pred, labels) -> float:
    from sklearn.metrics import f1_score
    return float(f1_score(gold, pred, labels=sorted(set(gold)), average="macro", zero_division=0))


def acc(gold, pred) -> float:
    return sum(g == p for g, p in zip(gold, pred)) / max(len(gold), 1)


# ------------------------------------------------------------------ Lot D: retrieval

LANG_FIELDS = (("EN", "query_en"), ("FR", "query_fr"), ("AR", "query_ar"), ("TN", "query_tn"))
MULTI = Path("labels/queries_multi.tsv")


def all_queries() -> list[dict]:
    """The 30 test queries with their four language versions (EN, FR from queries.tsv; AR and Tunisian
    arabizi from queries_multi.tsv, same qids)."""
    from scilit.evaluation.judge import queries
    multi = {r["qid"]: r for r in csv.DictReader(MULTI.open(encoding="utf-8"), delimiter="\t")} if MULTI.exists() else {}
    return [{**q, **multi.get(q["qid"], {})} for q in queries()]


def scope_test() -> list[dict]:
    """Out-of-scope test questions, one row per question with its four language versions."""
    if SCOPE_TEST.exists():
        return list(csv.DictReader(SCOPE_TEST.open(encoding="utf-8"), delimiter="\t"))
    return [{"sid": f"o{i}", "kind": "legacy", "query_en": x} for i, x in enumerate(OUT_OF_SCOPE, 1)]


def retrieval(searcher, qrels: dict, errors: list) -> dict:
    """BM25 (Bronze) per language, without and with the lexicon translation, vs random ranking.
    Language identification (rules) is scored on the same questions."""
    from scilit.evaluation.retrieval_eval import scores
    from scilit.retrieval.build_index import tokenize
    from scilit.retrieval.lexicon import detect_lang, translate
    papers = sorted({c["paper_id"] for c in searcher.chunks.values()})
    rng = random.Random(0)
    qs = all_queries()
    rnd = np.array([np.mean([scores(rng.sample(papers, 20), qrels.get(q["qid"], {})) for _ in range(200)], axis=0)
                    for q in qs]).mean(0)
    out = {"random": dict(zip(["recall10", "mrr", "ndcg10"], rnd.round(3).tolist())), "lang_id": {}}
    for lang, field in LANG_FIELDS:
        rows = [q for q in qs if q.get(field)]
        if not rows:
            continue
        out["lang_id"][lang] = {"correct": sum(detect_lang(q[field]) == lang for q in rows), "n": len(rows)}
        for q in rows:
            got = detect_lang(q[field])
            if got != lang:
                errors.append(("language id", f"{lang} question detected as {got}", q[field], got, lang))
        for method in ("bm25", "bm25_lex"):
            if lang == "EN" and method == "bm25_lex":
                continue                                    # English questions are not translated
            res_all = []
            for q in rows:
                rel = qrels.get(q["qid"], {})
                res = searcher.search(q[field], k=20, method=method)
                ranked = [r["paper_id"] for r in res]
                res_all.append(scores(ranked, rel))
                main = method == ("bm25" if lang == "EN" else "bm25_lex")
                if not main:
                    continue
                if lang != "EN":
                    if scores(ranked, rel)[0] == 0:
                        tr = translate(q[field])
                        cat = ("no domain term translated" if not tr["matches"]
                               else "translated terms too generic")
                        errors.append(("retrieval", f"{lang}: {cat}", q[field],
                                       f"-> {tr['query']!r}; #1 {res[0]['title'] if res else 'no result'}", q["query_en"]))
                    continue
                qt = set(tokenize(q[field]))
                for r in res[:10]:
                    if rel.get(r["paper_id"]) != 0:
                        continue                             # relevant, partly relevant, or never judged
                    matched = qt & set(tokenize(searcher.chunks[r["chunk_id"]]["header"] + " " + r["text"]))
                    cat = ("match inside a related-work section" if r["section"] == "related_work"
                           else "single query word matched" if len(matched) <= 1
                           else "query words matched, different topic")
                    errors.append(("retrieval", cat, q[field],
                                   f"#{r['rank']} {r['title']} [{', '.join(sorted(matched))}]", "judged not relevant"))
                top = {r["paper_id"] for r in res[:10]}
                for pid, g in rel.items():
                    if g == 2 and pid not in top:
                        words = set()
                        for cid in searcher.chunks_by_paper.get(pid, []):
                            c = searcher.chunks[cid]
                            words |= set(tokenize(c["header"] + " " + c["text"]))
                        shared = qt & words
                        cat = ("vocabulary mismatch (<= 1 query word in the paper)" if len(shared) <= 1
                               else "relevant paper ranked below 10")
                        errors.append(("retrieval", cat, q[field], f"missed: {searcher.titles.get(pid, pid)}",
                                       f"relevant; shares [{', '.join(sorted(shared))}]"))
            m = np.array(res_all).mean(0)
            out.setdefault(lang, {"n": len(rows)})[method] = dict(zip(["recall10", "mrr", "ndcg10"], m.round(3).tolist()))
    return out


# ------------------------------------------------------------------ Lot B: sections

def sections_export() -> None:
    """A fixed random sample of headings from dev and test papers, for labelling. The sheet shows the
    heading, its parent heading and the first sentence of the section, never the rule's decision."""
    from scilit.generation.reader import DOCUMENTS
    split = json.loads(Path("configs/splits.json").read_text(encoding="utf-8"))
    which = {p: "dev" for p in split["dev"]} | {p: "test" for p in split["test"]}
    pool = {"dev": [], "test": []}
    for line in DOCUMENTS.open(encoding="utf-8"):
        doc = json.loads(line)
        if doc["id"] not in which:
            continue
        parent = ""
        for k, sec in enumerate(doc["sections"]):
            if not sec.get("heading"):
                continue
            if sec.get("level", 1) == 1:
                parent = sec["heading"]
            first = sec["sentences"][0]["text"] if sec.get("sentences") else ""
            pool[which[doc["id"]]].append({"paper_id": doc["id"], "section": k, "heading": sec["heading"],
                                           "parent": "" if sec.get("level", 1) == 1 else parent,
                                           "level": sec.get("level", 1), "first_sentence": first[:200],
                                           "rule": sec["type"]})
    rng = random.Random(0)
    items = []
    for s in ("dev", "test"):
        items += [{**it, "split": s} for it in rng.sample(pool[s], min(N_HEADINGS, len(pool[s])))]
    SDIR.mkdir(parents=True, exist_ok=True)
    with (SDIR / "key.jsonl").open("w", encoding="utf-8") as f:
        for i, it in enumerate(items, 1):
            f.write(json.dumps({"item": i, **it}, ensure_ascii=False) + "\n")
    with (SDIR / "headings.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["item", "parent_heading", "heading", "first_sentence", "label"])
        w.writerows([i, it["parent"], it["heading"], it["first_sentence"], ""] for i, it in enumerate(items, 1))
    print(f"{len(items)} headings -> {SDIR}/headings.csv. Label column: one of {', '.join(SECTION_LABELS)}")


def sections(errors: list) -> dict | None:
    from scilit.corpus.parse_pdf import section_type
    if not (SDIR / "headings.csv").exists():
        return None
    gold = {int(r["item"]): r["label"].strip().lower() for r in csv.DictReader((SDIR / "headings.csv").open(encoding="utf-8-sig"))
            if r["label"].strip().lower() in SECTION_LABELS}
    key = {it["item"]: it for it in map(json.loads, (SDIR / "key.jsonl").open(encoding="utf-8"))}
    if not gold:
        return None
    dev_gold = [gold[i] for i in gold if key[i]["split"] == "dev"]
    majority = Counter(dev_gold).most_common(1)[0][0]            # chosen on dev, never on test
    out = {"majority_class": majority, "labels": "LLM-labelled headings (declared)"}
    for s in ("dev", "test"):
        ids = [i for i in sorted(gold) if key[i]["split"] == s]
        g, p = [gold[i] for i in ids], [key[i]["rule"] for i in ids]
        out[s] = {"n": len(ids), "rules_macro_f1": round(macro(g, p, SECTION_LABELS), 3), "rules_acc": round(acc(g, p), 3),
                  "majority_macro_f1": round(macro(g, [majority] * len(g), SECTION_LABELS), 3),
                  "majority_acc": round(acc(g, [majority] * len(g)), 3)}
        for i in ids:
            it, gl = key[i], gold[i]
            if it["rule"] == gl:
                continue
            direct = section_type(it["heading"])
            cat = ("heading word unknown to the lexicon -> inherited parent type" if direct is None and it["level"] > 1
                   else "heading word unknown to the lexicon -> other" if direct is None
                   else "inside appendix: forced to appendix" if direct != it["rule"]
                   else "lexicon keyword points to another type")
            errors.append(("sections", cat, f"{it['parent'] + ' > ' if it['parent'] else ''}{it['heading']}", it["rule"], gl))
    return out


# ------------------------------------------------------------------ Lot B / C: claims by patterns, TF-IDF

def fired(text: str) -> tuple[str, str | None]:
    """roles.rules_predict with the cue that decided (None = no cue, default background)."""
    from scilit.extraction.roles import RULES
    low = text.lower()
    for lab, pat in RULES:
        m = re.search(pat, low)
        if m:
            return lab, m.group(0)
    return "background", None


def claims(errors: list) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from scilit.extraction.roles import LABELS, dedupe, load, rules_predict
    train, dev, test = load("train"), load("dev"), load("test")
    dev, test, info = dedupe(train, dev, test)
    majority = Counter(train[1]).most_common(1)[0][0]
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    lr = LogisticRegression(max_iter=2000, C=4.0, class_weight="balanced").fit(vec.fit_transform(train[0]), train[1])
    out = {"data": info, "majority_class": majority}
    for name, (x, y) in (("dev", dev), ("test", test)):
        rules, tf = rules_predict(x), lr.predict(vec.transform(x)).tolist()
        out[name] = {"n": len(y), "majority_macro_f1": round(macro(y, [majority] * len(y), LABELS), 3),
                     "rules_macro_f1": round(macro(y, rules, LABELS), 3), "rules_acc": round(acc(y, rules), 3),
                     "tfidf_macro_f1": round(macro(y, tf, LABELS), 3), "tfidf_acc": round(acc(y, tf), 3)}
        if name == "test":
            for text, g, p in zip(x, y, rules):
                if g == p:
                    continue
                lab, cue = fired(text)
                cat = ("no cue word: defaulted to background" if cue is None
                       else f"{lab} cue fired on another role")
                errors.append(("claims (patterns)", cat, text, f"{p} [cue: {cue}]" if cue else p, g))
    return out


# ------------------------------------------------------------------ Lot D: the Bronze pipeline's output

def output(searcher, qrels: dict) -> dict:
    """The Bronze pipeline end to end (review.run_review bronze=True) on the 30 test questions in each
    language, then on the out-of-scope questions."""
    from scilit.generation.reader import documents
    from scilit.generation.review import run_review, scope_threshold
    docs = documents()
    out = {"by_lang": {}}
    refs = valid = 0
    for lang, field in LANG_FIELDS:
        rows = [q for q in all_queries() if q.get(field)]
        lat, kept, prec, abst = [], [], [], 0
        for q in rows:
            t = time.time()
            r = run_review(q[field], searcher, bronze=True)
            lat.append(time.time() - t)
            abst += r["abstained"]
            kept.append(r["counts"]["supported"])
            rel = qrels.get(q["qid"], {})
            prec.append(sum(rel.get(c["paper_id"]) == 2 for c in r["cards"]) / max(len(r["cards"]), 1))
            for s_ in r["sentences"]:
                for cid in s_["cites"]:
                    refs += 1
                    c = r["claims"].get(cid)
                    if not c:
                        continue
                    try:
                        doc = docs.get(c["paper_id"])
                    except KeyError:
                        continue
                    text = {x["id"]: x["text"] for sec in doc["sections"] for x in sec["sentences"]}
                    valid += all(text.get(sid) == quote for sid, quote in zip(c["sources"], c["quotes"]))
        oos = [(x, x[field], run_review(x[field], searcher, bronze=True)["abstained"])
               for x in scope_test() if x.get(field)]
        kinds = sorted({x["kind"] for x, _, _ in oos})
        out["by_lang"][lang] = {"n": len(rows), "answered": len(rows) - abst, "threshold": scope_threshold(lang),
                                "precision_at_8_relevant": round(st.mean(prec), 3),
                                "kept_per_review": round(st.mean(kept), 2),
                                "latency_s_mean": round(st.mean(lat), 2), "latency_s_max": round(max(lat), 2),
                                "out_n": len(oos), "out_abstained": sum(a for _, _, a in oos),
                                "out_by_kind": {k: f"{sum(a for x, _, a in oos if x['kind'] == k)}/"
                                                   f"{sum(1 for x, _, _ in oos if x['kind'] == k)}" for k in kinds},
                                "scope_balanced_accuracy": round(((len(rows) - abst) / len(rows)
                                                                  + sum(a for _, _, a in oos) / max(len(oos), 1)) / 2, 3),
                                "out_of_scope": [{"query": q, "kind": x["kind"], "abstained": a} for x, q, a in oos]}
    en = out["by_lang"]["EN"]
    oos = [(d["query"], d["abstained"]) for d in en["out_of_scope"]]
    out.update({"scope_balanced_accuracy": en["scope_balanced_accuracy"], "out_n": en["out_n"],
                "in_scope_answered": f"{en['answered']}/{en['n']}", "queries": en["n"],
                "references": refs, "references_existing": round(valid / max(refs, 1), 3),
                "precision_at_8_relevant": en["precision_at_8_relevant"], "kept_per_review": en["kept_per_review"],
                "abstained": en["n"] - en["answered"], "latency_s_mean": en["latency_s_mean"],
                "latency_s_max": en["latency_s_max"], "scope_threshold": scope_threshold("EN"),
                "out_of_scope_abstained": f"{sum(a for _, a in oos)}/{len(oos)}",
                "out_of_scope": [{"query": x, "abstained": a} for x, a in oos]})
    return out


# ------------------------------------------------------------------ scope rule

def best_coverage(searcher, query: str) -> float:
    """The scope score the Bronze pipeline computes (review.read): question translated by the lexicon,
    BM25 top papers, best IDF-weighted coverage."""
    from scilit.generation.review import K_PAPERS
    from scilit.retrieval.lexicon import translate
    tr = translate(query)
    return max((searcher.coverage(tr["query"], r["chunk_id"], len(tr["unknown"]))
                for r in searcher.search(tr["query"], k=K_PAPERS, method="bm25")), default=0.0)


def dev_scope_rows() -> list[dict]:
    """Dev questions for the scope rule: labels/dev_scope.tsv (mixed languages) + labels/dev_scope_multi.tsv
    (the in-scope ones in French, Arabic and Tunisian, more out-of-scope ones). Never the test set."""
    rows = list(csv.DictReader(DEV_SCOPE.open(encoding="utf-8"), delimiter="\t"))
    if DEV_SCOPE_MULTI.exists():
        rows += list(csv.DictReader(DEV_SCOPE_MULTI.open(encoding="utf-8"), delimiter="\t"))
    return rows


def balanced(in_cov: list[float], out_cov: list[float], t: float) -> float:
    return (sum(c >= t for c in in_cov) / max(len(in_cov), 1) + sum(c < t for c in out_cov) / max(len(out_cov), 1)) / 2


def pick_threshold(in_c: list[float], out_c: list[float]) -> tuple[float, float]:
    """Best balanced accuracy; among equally good thresholds, the middle of the widest gap."""
    allc = in_c + out_c
    pts = sorted(set(allc))
    cands = [(a + b) / 2 for a, b in zip(pts, pts[1:])] or [0.0]
    best = max(balanced(in_c, out_c, t) for t in cands)
    good = [t for t in cands if balanced(in_c, out_c, t) == best]
    return max(good, key=lambda t: min(abs(t - c) for c in allc)), best


def tune_scope() -> None:
    """One threshold per detected language (EN, FR, AR, TN): translated questions keep fewer words, so
    their coverage is lower and one shared threshold would refuse most of them. Chosen on the dev
    questions only (labels/dev_scope*.tsv), never on the test set."""
    from datetime import date
    from scilit.generation.review import SCOPE_FILE
    from scilit.retrieval.lexicon import detect_lang
    from scilit.retrieval.search import Searcher
    searcher = Searcher()
    rows = dev_scope_rows()
    cov = [(best_coverage(searcher, r["query"]), r["in_scope"] == "1", r["query"], detect_lang(r["query"])) for r in rows]
    thr, acc_ = {}, {}
    for lang in ("EN", "FR", "AR", "TN"):
        sub = [x for x in cov if x[3] == lang]
        if not sub:
            continue
        t, best = pick_threshold([c for c, i, _, _ in sub if i], [c for c, i, _, _ in sub if not i])
        thr[lang], acc_[lang] = round(t, 3), {"balanced_accuracy": round(best, 3),
                                              "in": sum(i for _, i, _, _ in sub), "out": sum(not i for _, i, _, _ in sub)}
    SCOPE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCOPE_FILE.write_text(json.dumps({"scope_threshold": thr, "dev": acc_,
                                      "chosen_on": f"{DEV_SCOPE.as_posix()} + {DEV_SCOPE_MULTI.as_posix()}",
                                      "date": str(date.today())}, indent=1), encoding="utf-8")
    for c, i, q, lang in sorted(cov, key=lambda x: (x[3], x[0])):
        print(f"  {lang} {c:.3f} {'in ' if i else 'OUT'} {'answered' if c >= thr[lang] else 'abstains'}  {q}")
    print(f"thresholds {thr} (dev balanced accuracy {acc_}) -> {SCOPE_FILE}")


# ------------------------------------------------------------------ freeze proof

def freeze() -> list[dict]:
    """The frozen evaluation files with their recorded SHA-256 and freeze date (configs/frozen.json),
    and whether each file still has that hash today (scilit.evaluation.frozen check)."""
    from scilit.evaluation.frozen import check
    return check(quiet=True)


# ------------------------------------------------------------------ report

FIXES = {   # (component, category start) -> correction idea, for Table 3
    ("retrieval", "relevant paper ranked below 10"): "more candidates per paper (k), or the dense addition",
    ("retrieval", "query words matched, different topic"): "phrase matching (bigrams) for multi-word terms",
    ("retrieval", "single query word matched"): "minimum share of query words before a paper is kept",
    ("retrieval", "match inside a related-work section"): "lower weight for related-work passages",
    ("retrieval", "vocabulary mismatch"): "synonym lexicon, or the dense addition",
    ("retrieval", "FR:"): "extend the lexicon beyond theme vocabulary",
    ("retrieval", "AR:"): "extend the lexicon; better Arabic stemming",
    ("retrieval", "TN:"): "Tunisian spelling variants in the lexicon",
    ("language id", ""): "more Tunisian function words, measured on a dev set",
    ("sections", "heading word unknown"): "learn types from section content (TF-IDF on first sentences)",
    ("sections", "lexicon keyword points"): "order of lexicon rules; position of the section in the paper",
    ("sections", "inside appendix"): "stop forcing appendix type for numbered appendix sections",
    ("claims (patterns)", "no cue word"): "learned classifier (TF-IDF, then SciBERT)",
    ("claims (patterns)", ""): "position of the cue in the sentence; cue lists per section type",
}


def fix_for(comp: str, cat: str) -> str:
    hits = [(k, v) for (c, k), v in FIXES.items() if c == comp and cat.startswith(k)]
    return max(hits, key=lambda x: len(x[0]))[1] if hits else ""


def short(x: str, n: int = 70) -> str:
    x = " ".join(str(x).split())
    return x if len(x) <= n else x[: n - 1] + "…"


def run() -> None:
    from scilit.evaluation.retrieval_eval import load_qrels
    from scilit.retrieval.search import Searcher
    searcher, qrels, errors = Searcher(), load_qrels("labels/qrels_chatgpt.tsv"), []
    res = {"retrieval": retrieval(searcher, qrels, errors)}
    print("retrieval done", flush=True)
    res["sections"] = sections(errors)
    res["claims"] = claims(errors)
    print("rules done", flush=True)
    res["output"] = output(searcher, qrels)
    res["freeze"] = freeze()
    Path("reports").mkdir(exist_ok=True)
    with Path("reports/bronze_errors.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["component", "category", "input", "output", "reference"])
        w.writerows(errors)
    cats = Counter((e[0], e[1]) for e in errors)
    first = {}
    for e in errors:
        first.setdefault((e[0], e[1]), e)
    res["errors"] = {f"{c} | {k}": n for (c, k), n in sorted(cats.items())}
    Path("reports/bronze_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    R, S, C, O = res["retrieval"], res["sections"], res["claims"], res["output"]
    e, rnd = R["EN"], R["random"]
    md = ["# Bronze evaluation (classical components only)", "",
          "Every number below comes from `python -m scilit.evaluation.bronze_eval run` on the frozen test files "
          "(hashes at the end). Rules and thresholds were set on dev data only. No neural model is loaded.", "",
          "## Table 1 — Results per component on the frozen test set", "",
          "| Component | Lot | Bronze method | Trivial baseline | Metric | Baseline | Bronze | N test |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |",
          f"| Retrieval (EN) | D | BM25 | random ranking | Recall@10 (↑) | {rnd['recall10']} | {e['bm25']['recall10']} | {e['n']} queries |",
          f"| Retrieval (EN) | D | BM25 | random ranking | MRR (↑) | {rnd['mrr']} | {e['bm25']['mrr']} | {e['n']} queries |"]
    for lang in ("FR", "AR", "TN"):
        if lang in R:
            md.append(f"| Retrieval ({lang}) | D | lexicon translation + BM25 | BM25 without lexicon | Recall@10 (↑) | "
                      f"{R[lang]['bm25']['recall10']} | {R[lang]['bm25_lex']['recall10']} | {R[lang]['n']} queries |")
    li = R["lang_id"]
    md.append(f"| Language identification | E | script + function-word rules | majority (EN) | accuracy (↑) | "
              f"{round(li['EN']['n'] / sum(v['n'] for v in li.values()), 3)} | "
              f"{round(sum(v['correct'] for v in li.values()) / sum(v['n'] for v in li.values()), 3)} | "
              f"{sum(v['n'] for v in li.values())} questions |")
    if S:
        md.append(f"| Sections | B | heading lexicon + inheritance | majority ({S['majority_class']}) | macro-F1 (↑) | "
                  f"{S['test']['majority_macro_f1']} | {S['test']['rules_macro_f1']} | {S['test']['n']} headings |")
    t = C["test"]
    md += [f"| Claims (sentence roles) | B | cue patterns | majority ({C['majority_class']}) | macro-F1 (↑) | {t['majority_macro_f1']} | {t['rules_macro_f1']} | {t['n']} sentences |",
           f"| Claims (sentence roles) | C | TF-IDF 1-2 grams + logistic regression | majority ({C['majority_class']}) | macro-F1 (↑) | {t['majority_macro_f1']} | {t['tfidf_macro_f1']} | {t['n']} sentences |",
           f"| Review by template | D | BM25 + quoted sentences | — | references that exist (↑) | — | {O['references_existing']} | {O['references']} references |",
           f"| Out-of-scope rule (EN) | E | IDF-weighted coverage ≥ {O['scope_threshold']} (chosen on dev) | always answer | balanced accuracy (↑) | 0.5 | {O['scope_balanced_accuracy']} | {O['queries']} in + {O.get('out_n', len(OUT_OF_SCOPE))} out |",
           "", "Rule components on dev and test separately (macro-F1):", "",
           "| Component | dev | test |", "| --- | --- | --- |"]
    if S:
        md.append(f"| Sections (rules) | {S['dev']['rules_macro_f1']} (n={S['dev']['n']}) | {S['test']['rules_macro_f1']} (n={S['test']['n']}) |")
    md += [f"| Claims (cue patterns) | {C['dev']['rules_macro_f1']} (n={C['dev']['n']}) | {t['rules_macro_f1']} (n={t['n']}) |",
           "", f"Bronze pipeline on the {O['queries']} English test questions: {O['kept_per_review']} quoted sentences per review, "
           f"{O['precision_at_8_relevant']} of the papers read judged relevant, latency {O['latency_s_mean']} s "
           f"(max {O['latency_s_max']} s); in-scope questions answered {O['in_scope_answered']}, "
           f"out-of-scope questions abstained {O['out_of_scope_abstained']}.",
           "", "## Table 2 — Results per language (the same 30 test questions in four versions)", "",
           "| Component | Metric | EN | FR | AR | TN (arabizi) |", "| --- | --- | --- | --- | --- | --- |"]
    L = [x for x in ("EN", "FR", "AR", "TN") if x in R]
    def row(name, metric, f):
        return f"| {name} | {metric} | " + " | ".join(f(x) for x in L) + " |"
    md += [row("Retrieval, BM25 alone", "Recall@10", lambda x: str(R[x]["bm25"]["recall10"])),
           row("Retrieval, lexicon + BM25", "Recall@10", lambda x: "—" if x == "EN" else str(R[x]["bm25_lex"]["recall10"])),
           row("Retrieval, lexicon + BM25", "MRR", lambda x: str(R[x]["bm25"]["mrr"]) if x == "EN" else str(R[x]["bm25_lex"]["mrr"])),
           row("Language identification", "accuracy", lambda x: f"{li[x]['correct']}/{li[x]['n']}"),
           row("Bronze pipeline", "questions answered", lambda x: f"{O['by_lang'][x]['answered']}/{O['by_lang'][x]['n']}"),
           row("Bronze pipeline", "scope threshold (dev)", lambda x: str(O['by_lang'][x]['threshold'])),
           row("Out-of-scope test", "questions refused", lambda x: f"{O['by_lang'][x].get('out_abstained', '—')}/{O['by_lang'][x].get('out_n', '—')}"),
           *[row("Out-of-scope test", f"refused, {k.replace('_', ' ')}", lambda x, k=k: O['by_lang'][x].get('out_by_kind', {}).get(k, '—'))
             for k in sorted(O['by_lang']['EN'].get('out_by_kind', {}))],
           row("Scope rule", "balanced accuracy", lambda x: str(O['by_lang'][x].get('scope_balanced_accuracy', '—'))),
           row("Bronze pipeline", "papers read judged relevant", lambda x: str(O['by_lang'][x]['precision_at_8_relevant'])),
           "", "AR and TN questions are translations of the English test questions written by an LLM (declared); "
           "the lexicon was built from configs/themes.yaml only. Out-of-scope test questions: labels/scope_test.tsv "
           "(everyday questions, and near misses from other sciences that share vocabulary with the corpus).",
           "", "## Table 3 — Error analysis", "",
           f"{len(errors)} errors, one per row in `reports/bronze_errors.csv` (input, output, reference, category).", "",
           "| Component | Category | Count | Example | Correction idea |", "| --- | --- | --- | --- | --- |"]
    for (c, k), n in sorted(cats.items(), key=lambda x: (x[0][0], -x[1])):
        ex = first[(c, k)]
        md.append(f"| {c} | {k} | {n} | {short(ex[2], 60)} → {short(ex[3], 45)} | {fix_for(c, k)} |")
    md += ["", "## Frozen test files", "", "| File | SHA-256 (16) | Frozen on | Unchanged |", "| --- | --- | --- | --- |"]
    md += [f"| {x['file']} | {x['sha256'][:16]} | {x['date']} | {'yes' if x['ok'] else 'NO'} |" for x in res["freeze"]]
    if not S:
        md += ["", "Sections not scored yet: run `sections-export`, fill labels/sections/headings.csv, run again."]
    Path("reports/bronze_eval.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sections-export", "tune-scope", "run"])
    a = ap.parse_args()
    {"sections-export": sections_export, "tune-scope": tune_scope, "run": run}[a.cmd]()


if __name__ == "__main__":
    main()
