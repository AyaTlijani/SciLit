"""
SciLit - evaluation/roles_errors.py
Gold (completes Silver): error analysis of the sentence-role classifier on the deduplicated CSAbstruct test set.

Every error of the saved SciBERT model (models/roles_scibert, the one the pipeline uses) is categorised by
REPRODUCIBLE rules (no judgement call), from the cue phrases of the rule baseline (roles.RULES) and the
sentence's position in its abstract:
  no cue             the sentence has no role cue at all: its role is given by its position and its
                     neighbours, which a one-sentence classifier cannot see
  competing cues     cues of two or more roles ("we propose X, which outperforms Y")
  misleading cue     only the PREDICTED role's cue is present (the model followed a surface cue)
  cue ignored        only the GOLD role's cue is present, the model predicted something else
  'other' boundary   gold or predicted role is "other" (CSAbstruct's catch-all)
  other cue          a cue of a third role only
Also: the confusion matrix, error rate by position in the abstract (first / middle / last third) and by
sentence length, and a sample of 40 errors in reports/roles_errors.csv with an EMPTY column for a person to
confirm or correct the category (never filled automatically).

--system tfidf runs the same analysis on the TF-IDF baseline (no GPU, no saved model needed);
--system scibert_ctx on the context model (models/roles_scibert_ctx, roles.py --context): do its errors
move out of the 'no cue' category, as the analysis predicts?

Output: reports/roles_errors.md, reports/roles_errors.json, reports/roles_errors.csv
Usage : python -m scilit.evaluation.roles_errors                # SciBERT (saved model; GPU advised)
        python -m scilit.evaluation.roles_errors --system tfidf
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from collections import Counter
from pathlib import Path

from scilit.extraction.roles import LABELS, RULES, context_text, dedupe, norm

REP = Path("reports")
CSAB = Path("data/external/csabstruct")
N_SAMPLE, SEED = 40, 0


def load_with_position(split: str) -> list[dict]:
    out = []
    for line in (CSAB / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            ex = json.loads(line)
            n = len(ex["sentences"])
            out += [{"text": t, "gold": l.lower(), "pos": i / max(1, n - 1), "abstract": ex.get("abstract_id"),
                     "context": context_text(ex["sentences"], i)}
                     for i, (t, l) in enumerate(zip(ex["sentences"], ex["labels"]))]
    return out


def cues(text: str) -> set[str]:
    low = text.lower()
    return {lab for lab, pat in RULES if re.search(pat, low)}


def category(gold: str, pred: str, text: str) -> str:
    if "other" in (gold, pred):
        return "'other' boundary"
    c = cues(text)
    if not c:
        return "no cue"
    if len(c) >= 2:
        return "competing cues"
    if c == {pred}:
        return "misleading cue"
    if c == {gold}:
        return "cue ignored"
    return "other cue"


def predictions(system: str, train: list[dict], test: list[dict]) -> list[str]:
    if system == "tfidf":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        lr = LogisticRegression(max_iter=2000, C=4.0, class_weight="balanced")
        lr.fit(vec.fit_transform([x["text"] for x in train]), [x["gold"] for x in train])
        return lr.predict(vec.transform([x["text"] for x in test])).tolist()
    from scilit.extraction.roles import predict_saved
    if system == "scibert_ctx":
        return predict_saved([(x["text"], x["context"]) for x in test], Path("models/roles_scibert_ctx"))
    return predict_saved([x["text"] for x in test])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", choices=["scibert", "scibert_ctx", "tfidf"], default="scibert")
    a = ap.parse_args()
    train, dev, test = (load_with_position(s) for s in ("train", "dev", "test"))
    # the same deduplication as roles.py, so these are the reported test sentences
    _, test_pair, _ = dedupe(([x["text"] for x in train], [x["gold"] for x in train]),
                             ([x["text"] for x in dev], [x["gold"] for x in dev]),
                             ([x["text"] for x in test], [x["gold"] for x in test]))
    seen = {norm(x["text"]) for x in train} | {norm(x["text"]) for x in dev}
    test = [x for x in test if norm(x["text"]) not in seen]
    assert len(test) == len(test_pair[0])
    pred = predictions(a.system, train, test)
    errors = []
    for x, p in zip(test, pred):
        if p != x["gold"]:
            errors.append({**x, "pred": p, "category": category(x["gold"], p, x["text"]),
                           "third": "first" if x["pos"] < 1 / 3 else "last" if x["pos"] > 2 / 3 else "middle",
                           "words": len(x["text"].split())})
    third = lambda x: "first" if x["pos"] < 1 / 3 else "last" if x["pos"] > 2 / 3 else "middle"
    by_third = {t: (sum(e["third"] == t for e in errors), sum(third(x) == t for x in test)) for t in ("first", "middle", "last")}
    length = lambda w: "short (<15 words)" if w < 15 else "long (>35 words)" if w > 35 else "medium"
    by_len = {b: (sum(length(e["words"]) == b for e in errors), sum(length(len(x["text"].split())) == b for x in test))
              for b in ("short (<15 words)", "medium", "long (>35 words)")}
    conf = Counter((e["gold"], e["pred"]) for e in errors)
    res = {"system": a.system, "test": len(test), "errors": len(errors), "error_rate": round(len(errors) / len(test), 3),
           "categories": dict(Counter(e["category"] for e in errors).most_common()),
           "confusions": {f"{g} -> {p}": n for (g, p), n in conf.most_common()},
           "by_position": {k: {"errors": e, "n": n, "rate": round(e / n, 3) if n else None} for k, (e, n) in by_third.items()},
           "by_length": {k: {"errors": e, "n": n, "rate": round(e / n, 3) if n else None} for k, (e, n) in by_len.items()}}
    rng = random.Random(SEED)
    sample = rng.sample(errors, min(N_SAMPLE, len(errors)))
    REP.mkdir(exist_ok=True)
    suffix = {"scibert": "", "scibert_ctx": "_ctx", "tfidf": "_tfidf"}[a.system]
    with (REP / f"roles_errors{suffix}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "sentence", "gold", "predicted", "position", "rule_category", "human_category (confirm or correct)", "note"])
        w.writerows([i, e["text"], e["gold"], e["pred"], round(e["pos"], 2), e["category"], "", ""] for i, e in enumerate(sample, 1))
    (REP / f"roles_errors{suffix}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (REP / f"roles_errors{suffix}.md").write_text(to_md(res, sample, suffix), encoding="utf-8")
    print(f"-> {REP / f'roles_errors{suffix}.md'}: {len(errors)} errors of {len(test)}")


def to_md(res: dict, sample: list[dict], suffix: str) -> str:
    name = {"scibert": "SciBERT (saved model)", "scibert_ctx": "SciBERT with context (position + neighbours)",
            "tfidf": "TF-IDF + LR"}[res["system"]]
    md = [f"# Sentence roles: error analysis, {name}", "",
          f"Deduplicated CSAbstruct test set: {res['errors']} errors of {res['test']} sentences "
          f"(error rate {res['error_rate']}). Every error is categorised by rules (`roles_errors.py`).", "",
          "| Category | Errors | Share |", "| --- | --- | --- |"]
    md += [f"| {k} | {v} | {v / res['errors']:.2f} |" for k, v in res["categories"].items()]
    md += ["", "## Most frequent confusions (gold -> predicted)", "", "| Confusion | Errors |", "| --- | --- |"]
    md += [f"| {k} | {v} |" for k, v in list(res["confusions"].items())[:8]]
    md += ["", "## Where the errors are", "", "| Position in the abstract | Errors / sentences | Error rate |", "| --- | --- | --- |"]
    md += [f"| {k} third | {v['errors']} / {v['n']} | {v['rate']} |" for k, v in res["by_position"].items()]
    md += ["", "| Sentence length | Errors / sentences | Error rate |", "| --- | --- | --- |"]
    md += [f"| {k} | {v['errors']} / {v['n']} | {v['rate']} |" for k, v in res["by_length"].items()]
    md += ["", f"## Sample for a human check (`reports/roles_errors{suffix}.csv`, {len(sample)} errors)", "",
           "| # | Sentence | Gold | Predicted | Rule category |", "| --- | --- | --- | --- | --- |"]
    md += [f"| {i} | {e['text'][:140].replace('|', '/')}{'…' if len(e['text']) > 140 else ''} | {e['gold']} | {e['pred']} | {e['category']} |"
           for i, e in enumerate(sample, 1)]
    md += ["", "Reading: 'no cue' errors are the price of classifying each sentence alone (the published 83.1 reads the "
           "whole abstract); they concentrate where the position says more than the words.", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
