"""
SciLit - evaluation/agreement.py
Inter-annotator agreement between the human relevance judgments and the two LLM label sets: ChatGPT
(labels/qrels_chatgpt.tsv, the original test labels) and Claude (labels/qrels_claude.tsv, the same 530 pool
pairs judged blind). Annotation guide: docs/annotation_guide.md.

  pairs     the (query, paper) pairs judged by both (labels/qrels.tsv, labels/qrels_chatgpt.tsv)
  3 levels  0 not relevant / 1 partly / 2 relevant: raw agreement and Cohen's kappa
  binary    two cuts: any relevance (1 or 2) vs none (0), the number reported in experiments.md (exp_003);
            and relevant (2) vs not (0 or 1), the stricter cut Recall@10 and MRR are built on
  kappa     (observed agreement - chance agreement) / (1 - chance agreement); chance agreement comes from
            each annotator's own label frequencies. 0 = chance, 1 = perfect; 0.61-0.80 = substantial
            (Landis and Koch, 1977)

Usage: python -m scilit.evaluation.agreement   -> reports/agreement.md
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

HUMAN, LLM, CLAUDE = Path("labels/qrels.tsv"), Path("labels/qrels_chatgpt.tsv"), Path("labels/qrels_claude.tsv")


def load(path: Path) -> dict:
    return {(r[0], r[1]): int(r[2]) for r in csv.reader(path.open(encoding="utf-8"), delimiter="\t") if len(r) >= 3}


def kappa(a: list, b: list) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / (n * n)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def confusion(a: list, b: list, labels: list, names: str = "human \\ ChatGPT") -> list[str]:
    rows = [f"| {names} | " + " | ".join(map(str, labels)) + " |", "| --- |" + " --- |" * len(labels)]
    for x in labels:
        rows.append(f"| {x} | " + " | ".join(str(sum(1 for p, q in zip(a, b) if p == x and q == y)) for y in labels) + " |")
    return rows


def main() -> None:
    h, c = load(HUMAN), load(LLM)
    keys = sorted(h.keys() & c.keys())
    a, b = [h[k] for k in keys], [c[k] for k in keys]
    agree = lambda x, y: sum(p == q for p, q in zip(x, y)) / len(keys)
    any_a, any_b = [int(x >= 1) for x in a], [int(x >= 1) for x in b]
    rel_a, rel_b = [int(x == 2) for x in a], [int(x == 2) for x in b]
    md = ["# Agreement: human vs ChatGPT relevance labels", "",
          f"{len(keys)} (query, paper) pairs judged by both annotators, drawn at random from the pool "
          "(`python -m scilit.evaluation.judge label`). Guide: `docs/annotation_guide.md`.", "",
          "| Scale | Agreement | Cohen's kappa |", "| --- | --- | --- |",
          f"| 3 levels (0 / 1 / 2) | {agree(a, b):.2f} | {kappa(a, b):.2f} |",
          f"| binary: any relevance (1-2) vs none (0) | {agree(any_a, any_b):.2f} | {kappa(any_a, any_b):.2f} |",
          f"| binary: relevant (2) vs not (0-1), the cut Recall@10 uses | {agree(rel_a, rel_b):.2f} | {kappa(rel_a, rel_b):.2f} |", "",
          "Most disagreements are 1 vs 2 (partly vs fully relevant); the two annotators almost never disagree on "
          "whether a paper is on topic at all.", "",
          "## Confusion (3 levels)", "", *confusion(a, b, [0, 1, 2])]
    if CLAUDE.exists():
        cl = load(CLAUDE)
        md += ["", "## Second LLM annotator: Claude", "",
               "Claude judged the same pool blind (without seeing the human or ChatGPT labels), with the same guide.", "",
               "| Pair | Pairs | 3 levels: agreement / kappa | any vs none: agreement / kappa | relevant vs not: agreement / kappa |",
               "| --- | --- | --- | --- | --- |"]
        for name, x, y in (("Claude vs human", cl, h), ("ChatGPT vs human", c, h), ("Claude vs ChatGPT", cl, c)):
            ks = sorted(x.keys() & y.keys())
            p, q = [x[k] for k in ks], [y[k] for k in ks]
            ag = lambda u, v: sum(i == j for i, j in zip(u, v)) / len(u)
            pa, qa = [int(i >= 1) for i in p], [int(i >= 1) for i in q]
            pr, qr = [int(i == 2) for i in p], [int(i == 2) for i in q]
            md.append(f"| {name} | {len(ks)} | {ag(p, q):.2f} / {kappa(p, q):.2f} | {ag(pa, qa):.2f} / {kappa(pa, qa):.2f} | "
                      f"{ag(pr, qr):.2f} / {kappa(pr, qr):.2f} |")
        share = lambda d: sum(v == 2 for v in d.values()) / len(d)
        keys2 = sorted(c.keys() & cl.keys())
        md += ["", f"Share of pool pairs graded 2 (relevant): ChatGPT {share({k: c[k] for k in keys2}):.2f}, "
               f"Claude {share({k: cl[k] for k in keys2}):.2f}, human {share(h):.2f} (on its {len(h)} pairs).", "",
               "### Confusion (3 levels), human vs Claude", "",
               *confusion([h[k] for k in keys], [cl[k] for k in keys], [0, 1, 2], "human \\ Claude")]
    Path("reports").mkdir(exist_ok=True)
    Path("reports/agreement.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
