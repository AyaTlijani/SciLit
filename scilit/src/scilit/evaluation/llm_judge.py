"""
SciLit - evaluation/llm_judge.py
Gold: a LOCAL LLM judge (Qwen2.5-7B, the model inside SciLit) validated against human labels before it
is trusted for anything.

Two tasks, the same instructions as the external annotators
  relevance  the 530 pool pairs (query, title + abstract), 0 / 1 / 2 with judge.INSTRUCTIONS' definitions.
             Validated on the 52 pairs a human labelled (labels/qrels.tsv): Cohen's kappa on 3 levels and on
             the two binary cuts, with a bootstrap 95% interval (52 pairs: wide), next to ChatGPT and Claude
             on the same 52 pairs; agreement with ChatGPT and Claude on all 530
  support    the 113 verifier items (labels/verify/items.jsonl): S / P / N / C with the exact prompt ChatGPT
             received (review_eval.GPT_PROMPT), compared with ChatGPT's labels and, once filled, with the
             human sheets A and B; MiniCheck's verdicts are not recomputed here (reports/verifier_eval_*.md)
Answers are cached (data/cache/judge_qwen.json): a second run calls no model. Qwen's labels are written to
labels/qrels_qwen.tsv and labels/verify/sheet_qwen.csv, LLM labels, never used as test labels.

Teacher / human check: labels/judge/sheet_teacher.csv, 40 pool pairs NOT among the 52, half where Qwen and
ChatGPT disagree, label column EMPTY. When someone fills it, this script adds those labels to the validation.

Output: reports/llm_judge.md, reports/llm_judge.json
Usage : python -m scilit.evaluation.llm_judge            # Ollama, ~15 min the first time
        python -m scilit.evaluation.llm_judge --report   # no model: report from the cache and the sheets
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

import numpy as np

from scilit.evaluation.agreement import kappa, load
from scilit.evaluation.judge import INSTRUCTIONS, POOL

CACHE = Path("data/cache/judge_qwen.json")
HUMAN, CHATGPT, CLAUDE = Path("labels/qrels.tsv"), Path("labels/qrels_chatgpt.tsv"), Path("labels/qrels_claude.tsv")
QWEN_QRELS = Path("labels/qrels_qwen.tsv")
VDIR = Path("labels/verify")
SHEET = Path("labels/judge/sheet_teacher.csv")
REP = Path("reports")
N_SHEET, SEED = 40, 0

REL_SCHEMA = {"type": "object", "required": ["grade"], "properties": {"grade": {"type": "integer", "enum": [0, 1, 2]}}}
SUP_SCHEMA = {"type": "object", "required": ["label"], "properties": {"label": {"type": "string", "enum": ["S", "P", "N", "C"]}}}


def cache() -> dict:
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {"relevance": {}, "support": {}}


def save(c: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=0), encoding="utf-8")


def judge_relevance(c: dict) -> None:
    from scilit.generation.llm import ollama
    head = INSTRUCTIONS.split("Reply with ONLY")[0].format(n=1).strip()
    items = [json.loads(l) for l in POOL.open(encoding="utf-8")]
    for i, it in enumerate(items, 1):
        key = f"{it['qid']}|{it['paper_id']}"
        if key in c["relevance"]:
            continue
        prompt = (f"{head}\nAnswer with the grade only.\n\nQUERY: {it['query']}\nTITLE: {it['title']}\n"
                  f"ABSTRACT: {it['abstract'][:2500]}")
        c["relevance"][key] = int(ollama(prompt, REL_SCHEMA)["grade"])
        if i % 25 == 0:
            save(c)
            print(f"relevance {i}/{len(items)}", flush=True)
    save(c)


def judge_support(c: dict) -> None:
    from scilit.evaluation.review_eval import GPT_PROMPT
    from scilit.generation.llm import ollama
    head = GPT_PROMPT.split("Reply with ONLY")[0].strip()
    for it in map(json.loads, (VDIR / "items.jsonl").open(encoding="utf-8")):
        key = str(it["item"])
        if key in c["support"]:
            continue
        prompt = f"{head}\nAnswer with the letter only.\n\nSOURCES: {' || '.join(it['sources'])}\nSENTENCE: {it['text']}"
        c["support"][key] = ollama(prompt, SUP_SCHEMA)["label"]
    save(c)


def kappa_ci(a: list[int], b: list[int], n: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng(SEED)
    a, b = np.array(a), np.array(b)
    ks = []
    for _ in range(n):
        i = rng.integers(0, len(a), len(a))
        if len(set(a[i])) > 1 or len(set(b[i])) > 1:
            ks.append(kappa(list(a[i]), list(b[i])))
    return round(float(np.percentile(ks, 2.5)), 2), round(float(np.percentile(ks, 97.5)), 2)


def scales(x: dict, y: dict, keys: list) -> dict:
    p, q = [x[k] for k in keys], [y[k] for k in keys]
    out = {"n": len(keys)}
    for name, f in (("3 levels", lambda v: v), ("any vs none", lambda v: int(v >= 1)), ("relevant vs not", lambda v: int(v == 2))):
        u, v = [f(i) for i in p], [f(i) for i in q]
        out[name] = {"agreement": round(sum(i == j for i, j in zip(u, v)) / len(u), 2), "kappa": round(kappa(u, v), 2),
                     "ci95": kappa_ci(u, v)}
    return out


def teacher_sheet(qwen: dict, gpt: dict, human: dict) -> None:
    if SHEET.exists():               # never overwrite labels someone may have entered
        return
    items = {f"{it['qid']}|{it['paper_id']}": it for it in map(json.loads, POOL.open(encoding="utf-8"))}
    keys = [k for k in items if tuple(k.split("|")) not in human and k in qwen]
    dis = [k for k in keys if gpt.get(tuple(k.split("|"))) is not None and gpt[tuple(k.split("|"))] != qwen[k]]
    agr = [k for k in keys if k not in set(dis)]
    rng = random.Random(SEED)
    pick = rng.sample(dis, min(N_SHEET // 2, len(dis)))
    pick += rng.sample(agr, min(N_SHEET - len(pick), len(agr)))
    rng.shuffle(pick)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    with SHEET.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "qid", "paper_id", "query", "title", "abstract", "label (0/1/2)", "note"])
        for i, k in enumerate(pick, 1):
            it = items[k]
            w.writerow([i, it["qid"], it["paper_id"], it["query"], it["title"], it["abstract"], "", ""])


def teacher_labels() -> dict:
    if not SHEET.exists():
        return {}
    out = {}
    for r in csv.DictReader(SHEET.open(encoding="utf-8-sig")):
        v = (r.get("label (0/1/2)") or "").strip()
        if v in {"0", "1", "2"}:
            out[(r["qid"], r["paper_id"])] = int(v)
    return out


def report(c: dict) -> dict:
    from scilit.evaluation.review_eval import read_sheet
    qwen = {tuple(k.split("|")): v for k, v in c["relevance"].items()}
    h, g = load(HUMAN), load(CHATGPT)
    cl = load(CLAUDE) if CLAUDE.exists() else {}
    res = {"relevance": {}, "support": {}}
    if qwen:
        with QWEN_QRELS.open("w", encoding="utf-8") as f:
            f.writelines(f"{q}\t{p}\t{v}\n" for (q, p), v in sorted(qwen.items()))
        k52 = sorted(h.keys() & qwen.keys())
        res["relevance"]["Qwen vs human"] = scales(qwen, h, k52)
        res["relevance"]["ChatGPT vs human"] = scales(g, h, sorted(h.keys() & g.keys()))
        if cl:
            res["relevance"]["Claude vs human"] = scales(cl, h, sorted(h.keys() & cl.keys()))
            res["relevance"]["Qwen vs Claude (pool)"] = scales(qwen, cl, sorted(cl.keys() & qwen.keys()))
        res["relevance"]["Qwen vs ChatGPT (pool)"] = scales(qwen, g, sorted(g.keys() & qwen.keys()))
        t = teacher_labels()
        if t:
            res["relevance"]["Qwen vs teacher sheet"] = scales(qwen, t, sorted(t.keys() & qwen.keys()))
            res["relevance"]["ChatGPT vs teacher sheet"] = scales(g, t, sorted(t.keys() & g.keys()))
        res["share_graded_2"] = {"Qwen": round(sum(v == 2 for v in qwen.values()) / len(qwen), 2)}
        teacher_sheet(c["relevance"], g, h)
    if c["support"]:
        qs = {int(k): v for k, v in c["support"].items()}
        with (VDIR / "sheet_qwen.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["item", "label"])
            w.writerows(sorted(qs.items()))
        for name in ("chatgpt", "A", "B"):
            other = read_sheet(VDIR / f"sheet_{name}.csv")
            ks = sorted(set(other) & set(qs))
            if ks:
                a4, b4 = ["SPNC".index(qs[k]) for k in ks], ["SPNC".index(other[k]) for k in ks]
                a2, b2 = [int(qs[k] == "S") for k in ks], [int(other[k] == "S") for k in ks]
                res["support"][f"Qwen vs {name}"] = {"n": len(ks), "kappa_4": round(kappa(a4, b4), 2), "kappa_binary": round(kappa(a2, b2), 2),
                                                      "ci95_binary": kappa_ci(a2, b2),
                                                      "agreement_binary": round(sum(x == y for x, y in zip(a2, b2)) / len(ks), 2)}
    return res


def to_md(res: dict) -> str:
    md = ["# LLM judge (Qwen2.5-7B) validated against human labels (Gold)", "",
          "Qwen judged every pair with the annotators' own instructions; its labels are LLM labels (`labels/qrels_qwen.tsv`, "
          "`labels/verify/sheet_qwen.csv`) and are never used as test labels. 95% intervals: bootstrap over pairs.", "",
          "## Relevance (0 / 1 / 2)", "",
          "| Pair | N | 3 levels: agr. / kappa [95% CI] | any vs none: agr. / kappa [95% CI] | relevant vs not: agr. / kappa [95% CI] |",
          "| --- | --- | --- | --- | --- |"]
    for name, r in res["relevance"].items():
        md.append(f"| {name} | {r['n']} | " + " | ".join(f"{r[s]['agreement']} / {r[s]['kappa']} [{r[s]['ci95'][0]}, {r[s]['ci95'][1]}]"
                                                         for s in ("3 levels", "any vs none", "relevant vs not")) + " |")
    if "share_graded_2" in res:
        md += ["", f"Share of pool pairs Qwen grades 2: {res['share_graded_2']['Qwen']} (ChatGPT 0.50, Claude 0.23, human 0.35 "
               "on its 52 pairs; `reports/agreement.md`)."]
    if res["support"]:
        md += ["", "## Support (S / P / N / C) on the verifier items", "",
               "| Pair | N | kappa 4 labels | kappa supported vs not [95% CI] | agreement (binary) |", "| --- | --- | --- | --- | --- |"]
        md += [f"| {k} | {v['n']} | {v['kappa_4']} | {v['kappa_binary']} [{v['ci95_binary'][0]}, {v['ci95_binary'][1]}] | "
               f"{v['agreement_binary']} |" for k, v in res["support"].items()]
        md += ["", "Human sheets `labels/verify/sheet_A.csv` and `sheet_B.csv`: rows appear here once they are filled."]
    md += ["", f"Teacher / human check: `{SHEET.as_posix()}` (40 pool pairs outside the 52, half where Qwen and ChatGPT disagree, label "
           "column empty). Fill the label column, then run `python -m scilit.evaluation.llm_judge --report`.",
           "", "Decision rule fixed before the run: the Qwen judge is usable as a relevance annotator only if its kappa with the "
           "human on the binary 'any vs none' cut is at least ChatGPT's; otherwise it is reported and not used."]
    q, g = res["relevance"].get("Qwen vs human"), res["relevance"].get("ChatGPT vs human")
    if q and g:
        ok = q["any vs none"]["kappa"] >= g["any vs none"]["kappa"]
        md.append(f"Verdict: kappa {q['any vs none']['kappa']} vs ChatGPT {g['any vs none']['kappa']} -> "
                  + ("usable as a relevance annotator (still declared as LLM labels)." if ok else "not used as an annotator."))
    md.append("")
    return "\n".join(md)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="no model call: report from the cache and the sheets")
    a = ap.parse_args()
    c = cache()
    if not a.report:
        judge_relevance(c)
        judge_support(c)
    res = report(c)
    REP.mkdir(exist_ok=True)
    (REP / "llm_judge.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (REP / "llm_judge.md").write_text(to_md(res), encoding="utf-8")
    print(f"-> {REP / 'llm_judge.md'}")


if __name__ == "__main__":
    main()
