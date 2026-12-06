"""
SciLit - evaluation/stance_eval.py
Evaluation of the stance meter (generation/stance.py) on saved review runs: no new reading needed.

  predict   for every question of a saved run (review_eval run --tag X): is it yes/no; for each paper with
            verified claims, its stance. Writes data/eval_runs/<X>/stance.jsonl and a labelling sheet
            labels/stance/sheet_<X>.csv (question, statement, paper, its verified claims, empty "label")
  score     reads the filled sheet (label = supports / contradicts / mixed / no answer) and reports
            accuracy and macro-F1 of the meter against the majority-class baseline, with the confusion
            table -> reports/stance_eval.md

The label is given from the same verified claims the meter saw, without seeing its answer (the sheet has
no prediction column). Labels by a human, or by an LLM declared as such (--labels).

Usage
  python -m scilit.evaluation.stance_eval predict --source final_test
  (fill labels/stance/sheet_final_test.csv, column "label")
  python -m scilit.evaluation.stance_eval score --source final_test [--labeller human|chatgpt]
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from sklearn.metrics import f1_score

from scilit.evaluation.review_eval import RUNS, load_runs
from scilit.generation import stance as S
from scilit.generation.review import claim_index

SHEETS = Path("labels/stance")


def predict(source: str) -> None:
    rows, sheet = [], []
    for r in load_runs(source):
        claims = claim_index(r["cards"])
        m = S.meter(r["query"], claims) if claims else None
        if not m:
            continue
        for p in m["papers"]:
            texts = [f"[{cid}] {c['text']}" for cid, c in claims.items() if c["paper_id"] == p["paper_id"]]
            rows.append({"qid": r["qid"], "query": r["query"], "statement": m["statement"], **p})
            sheet.append([r["qid"], r["query"], m["statement"], p["title"], "\n".join(texts), ""])
    out = RUNS / source / "stance.jsonl"
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    SHEETS.mkdir(parents=True, exist_ok=True)
    path = SHEETS / f"sheet_{source}.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["qid", "question", "statement", "paper", "verified claims", "label"])
        w.writerows(sheet)
    print(f"{len({x['qid'] for x in rows})} yes/no questions, {len(rows)} paper stances -> {out}")
    print(f"label sheet (supports / contradicts / mixed / no answer) -> {path}")


def score(source: str, labeller: str) -> None:
    pred = [json.loads(line) for line in (RUNS / source / "stance.jsonl").open(encoding="utf-8")]
    lab = {(r["qid"], r["paper"]): r["label"].strip().lower()
           for r in csv.DictReader((SHEETS / f"sheet_{source}.csv").open(encoding="utf-8-sig"))}
    pairs = [(lab[(p["qid"], p["title"])], p["stance"]) for p in pred if lab.get((p["qid"], p["title"])) in S.STANCES]
    if not pairs:
        raise SystemExit("No labelled row yet: fill the 'label' column of the sheet.")
    gold, got = [g for g, _ in pairs], [p for _, p in pairs]
    major = Counter(gold).most_common(1)[0][0]
    labels = [s for s in S.STANCES if s in gold or s in got]
    md = [f"# Stance meter — run `{source}`, labels by {labeller}", "",
          f"{len(pairs)} (question, paper) stances, {len({p['qid'] for p in pred})} yes/no questions.", "",
          "| System | Accuracy | Macro-F1 |", "| --- | --- | --- |",
          f"| majority class ({major}) | {sum(g == major for g in gold) / len(gold):.3f} | "
          f"{f1_score(gold, [major] * len(gold), labels=labels, average='macro', zero_division=0):.3f} |",
          f"| stance meter (Qwen on verified claims) | {sum(g == p for g, p in pairs) / len(pairs):.3f} | "
          f"{f1_score(gold, got, labels=labels, average='macro', zero_division=0):.3f} |", "",
          "| label \\ meter | " + " | ".join(labels) + " |", "| --- |" + " --- |" * len(labels)]
    md += [f"| {g} | " + " | ".join(str(sum(1 for a, b in pairs if a == g and b == p)) for p in labels) + " |" for g in labels]
    Path("reports/stance_eval.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["predict", "score"])
    ap.add_argument("--source", required=True, help="a saved run (review_eval run --tag ...)")
    ap.add_argument("--labeller", default="human", help="who filled the sheet (reported)")
    a = ap.parse_args()
    predict(a.source) if a.cmd == "predict" else score(a.source, a.labeller)


if __name__ == "__main__":
    main()
