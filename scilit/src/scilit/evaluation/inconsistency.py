"""
SciLit - evaluation/inconsistency.py
Gold: does a paper's ABSTRACT say something its RESULTS do not? (abstract vs results inconsistency)

Two detectors, the same as the review verifier's checks 3 and 4, applied to a paper against itself:
  rule       every claim-carrying number of an abstract sentence (verify.numbers: decimals, %, multipliers,
             integers > 10) must appear in the results part of the paper: sections experiments, results,
             discussion, conclusion, other, appendix, and the table / figure captions. The introduction is
             excluded (it restates the abstract). Matching tolerates rounding (abstract 3.2 = body 3.21) and
             percent vs fraction (85% = 0.85). No model, CPU.
  minicheck  the abstract sentence against the 5 results sentences sharing most content words with it;
             MiniCheck (Bespoke-MiniCheck-7B, Ollama) "No" -> inconsistent. Catches what a number rule
             cannot: a flipped direction ("improves" -> "degrades").
  focused    (Gold improvement, after the first MiniCheck run flagged 71 % of the CORRECT sentences) two
             changes, measured separately:
             anchored evidence  the results sentences that contain the sentence's own claim numbers come
                                first (the place where the result is reported), then the closest ones, 5 in all
             claim clauses      only the clauses that carry the claim (a number or a comparison word) are
                                checked, each alone; the method names and context around them, which no
                                results sentence repeats, no longer count. Inconsistent if any claim clause fails
             The evidence is chosen with the ORIGINAL sentence, so the three versions of a sentence face the same
             evidence; the clauses are taken from the text being checked (the detector never sees the original).

Evaluation on CONSTRUCTED perturbations (labels by construction, not human labels): abstract sentences whose
numbers are all found in the results (consistent ones), each used three ways, seed 0:
  original    unchanged                                     -> should NOT be flagged (false alarm rate)
  number      one claim number replaced by a value absent from the paper (x0.5, 0.8, 1.25 or 1.6)
  direction   one comparison word flipped (improves -> degrades, outperforms -> underperforms, higher -> lower...)
Real corpus scan: every abstract number not found in the results part. Most are expected to be parsing losses
(tables extracted as images, numbers computed from a table), not true inconsistencies: a sample of 40 flagged
sentences goes to labels/inconsistency/sheet_human.csv, label column EMPTY, for a human to fill
(categories in the sheet header). No label is ever filled automatically.

Files: labels/inconsistency/perturbations.jsonl (constructed set), labels/inconsistency/sheet_human.csv
Output: reports/inconsistency.md, reports/inconsistency.json
Usage : python -m scilit.evaluation.inconsistency            # rule detector, scan, perturbations, sheet (CPU)
        python -m scilit.evaluation.inconsistency --minicheck  # + the MiniCheck detector (Ollama, ~10 min)
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from pathlib import Path

from scilit.generation import verify as V

DOCS = Path("data/parsed/documents.jsonl")
OUT_DIR, REP = Path("labels/inconsistency"), Path("reports")
RESULTS_PART = {"experiments", "results", "discussion", "conclusion", "other", "appendix", "limitations"}
TOP_K, N_ITEMS, N_SHEET, SEED = 5, 150, 40, 0
FACTORS = [0.5, 0.8, 1.25, 1.6]
FLIPS = [("outperforms", "underperforms"), ("outperform", "underperform"), ("improves", "degrades"),
         ("improve", "degrade"), ("improved", "degraded"), ("improvement", "degradation"), ("increases", "decreases"),
         ("increase", "decrease"), ("reduces", "increases"), ("reduce", "increase"), ("higher", "lower"), ("lower", "higher"),
         ("better", "worse"), ("worse", "better"), ("more", "less"), ("faster", "slower"), ("gains", "losses"),
         ("superior", "inferior"), ("significantly", "marginally"), ("best", "worst")]
SHEET_CATEGORIES = "real inconsistency | number only in a table not parsed | computed from body numbers | parsing error | other"


def to_float(v: str) -> float:
    return float(v)


def decimals(v: str) -> int:
    return len(v.split(".")[1]) if "." in v else 0


def matches(v: str, body: set[float]) -> bool:
    """Is abstract value v (as verify.numbers writes it) in the body, up to rounding or a percent/fraction change?"""
    x, d = to_float(v), decimals(v)
    for b in body:
        for cand in (b, b * 100, b / 100):
            if abs(cand - x) < 1e-9 or round(cand, d) == x:
                return True
    return False


def parts(doc: dict) -> tuple[list[str], list[str]]:
    ab = [s["text"] for sec in doc["sections"] if sec["type"] == "abstract" for s in sec["sentences"]]
    res = [s["text"] for sec in doc["sections"] if sec["type"] in RESULTS_PART for s in sec["sentences"]]
    return ab, res + list(doc.get("captions", []))


def body_numbers(res: list[str]) -> set[float]:
    return {to_float(n) for t in res for n in V.numbers(t, every=True)}


def rule_flag(sentence: str, nums: set[float]) -> list[str]:
    """Claim numbers of the sentence not found in the results part (empty = consistent)."""
    return sorted(n for n in V.numbers(sentence) if not matches(n, nums))


def top_evidence(sentence: str, res: list[str], k: int = TOP_K) -> list[str]:
    w = V.words(sentence)
    ranked = sorted(range(len(res)), key=lambda i: -len(V.words(res[i]) & w))[:k]
    return [res[i] for i in sorted(ranked)]


def anchored_evidence(sentence: str, res: list[str], k: int = TOP_K) -> list[str]:
    """Results sentences reporting the sentence's own claim numbers first, then the lexically closest."""
    claim = V.numbers(sentence)
    w = V.words(sentence)
    overlap = lambda i: len(V.words(res[i]) & w)
    has = [i for i in range(len(res)) if claim and any(matches(n, {to_float(m) for m in V.numbers(res[i], every=True)})
                                                       for n in claim)]
    first = sorted(has, key=lambda i: -overlap(i))[:k]
    rest = [i for i in sorted(range(len(res)), key=lambda i: -overlap(i)) if i not in first][:k - len(first)]
    return [res[i] for i in sorted(first + rest)]


CLAUSE_SPLIT = re.compile(r";\s+|,\s+(?=(?:while|whereas|but|and|which|where|with|yielding|achieving|reaching|resulting)\b)|\s+(?=while\b|whereas\b)")
FLIP_WORDS = re.compile(r"\b(" + "|".join(sorted({w for pair in FLIPS for w in pair}, key=len, reverse=True)) + r")\b", re.I)


def claim_clauses(text: str) -> list[str]:
    """The clauses of a sentence that carry a claim (a claim number or a comparison word); the whole
    sentence if it has no such clause. Clauses under 4 words are merged into the previous one."""
    parts = []
    for c in CLAUSE_SPLIT.split(text):
        c = c.strip(" ,;.")
        if not c:
            continue
        if parts and len(c.split()) < 4:
            parts[-1] += ", " + c
        else:
            parts.append(c)
    claims = [c for c in parts if V.numbers(c) or FLIP_WORDS.search(c)]
    return claims or [text]


def docs():
    with DOCS.open(encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if d.get("structured"):
                yield d


def perturb_number(text: str, nums: set[float], rng: random.Random) -> tuple[str, str] | None:
    claim = V.numbers(text)
    for m in V.NUMBER.finditer(text):
        raw = m.group(1)
        key = raw.rstrip("0").rstrip(".") if "." in raw else raw
        if key not in claim:
            continue
        d = decimals(raw)
        for f in rng.sample(FACTORS, len(FACTORS)):
            new = round(float(raw) * f, d)
            s = f"{new:.{d}f}" if d else str(int(new))
            if s != raw and not matches(s.rstrip("0").rstrip(".") if "." in s else s, nums):
                return text[:m.start(1)] + s + text[m.end(1):], f"{raw} -> {s}"
    return None


def perturb_direction(text: str, rng: random.Random) -> tuple[str, str] | None:
    hits = [(a, b) for a, b in FLIPS if re.search(rf"\b{a}\b", text, flags=re.I)]
    if not hits:
        return None
    a, b = rng.choice(hits)
    m = re.search(rf"\b{a}\b", text, flags=re.I)
    word = m.group(0)
    repl = b.capitalize() if word[0].isupper() else b
    return text[:m.start()] + repl + text[m.end():], f"{word} -> {repl}"


def build(rng: random.Random) -> tuple[list[dict], dict, list[dict]]:
    """-> (perturbation items, scan statistics, flagged real sentences)."""
    pool, flagged = [], []
    scan = {"papers": 0, "papers_with_abstract_numbers": 0, "abstract_numbers": 0, "found": 0,
            "papers_flagged": 0, "sentences_with_numbers": 0, "sentences_flagged": 0}
    for d in docs():
        ab, res = parts(d)
        if not ab or not res:
            continue
        scan["papers"] += 1
        nums = body_numbers(res)
        any_num, any_flag = False, False
        for t in ab:
            claim = V.numbers(t)
            if not claim:
                continue
            any_num = True
            scan["sentences_with_numbers"] += 1
            scan["abstract_numbers"] += len(claim)
            miss = rule_flag(t, nums)
            scan["found"] += len(claim) - len(miss)
            if miss:
                any_flag = True
                scan["sentences_flagged"] += 1
                flagged.append({"paper_id": d["id"], "title": d.get("title", ""), "sentence": t, "numbers_missing": " ".join(miss),
                                "closest_results_sentences": " || ".join(top_evidence(t, res, 3))})
            else:
                pool.append((d["id"], t, res, nums))
        scan["papers_with_abstract_numbers"] += any_num
        scan["papers_flagged"] += any_flag
    rng.shuffle(pool)
    items = []
    for pid, t, res, nums in pool:
        if len(items) >= 3 * N_ITEMS:
            break
        pn, pd = perturb_number(t, nums, rng), perturb_direction(t, rng)
        if not (pn and pd):
            continue                  # same sentences in the three conditions: a paired comparison
        ev = top_evidence(t, res)     # evidence chosen with the ORIGINAL sentence, fixed for its variants
        for kind, text, change in (("original", t, ""), ("number", *pn), ("direction", *pd)):
            items.append({"paper_id": pid, "kind": kind, "text": text, "change": change, "original": t,
                          "inconsistent": kind != "original", "evidence": ev, "_nums": nums,
                          "_anchored": anchored_evidence(t, res)})
    return items, scan, flagged


def score(items: list[dict], key: str) -> dict:
    out = {}
    for kind in ("original", "number", "direction"):
        sub = [x for x in items if x["kind"] == kind]
        out[kind] = {"n": len(sub), "flagged": sum(x[key] for x in sub),
                     "rate": round(sum(x[key] for x in sub) / len(sub), 3) if sub else None}
    pos = [x for x in items if x["inconsistent"]]
    neg = [x for x in items if not x["inconsistent"]]
    tp, fp = sum(x[key] for x in pos), sum(x[key] for x in neg)
    rec, far = tp / len(pos) if pos else 0, fp / len(neg) if neg else 0
    out["overall"] = {"recall": round(rec, 3), "false_alarm": round(far, 3), "balanced_accuracy": round((rec + 1 - far) / 2, 3),
                      "precision": round(tp / (tp + fp), 3) if tp + fp else None}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minicheck", action="store_true", help="also run the MiniCheck detectors (Ollama)")
    ap.add_argument("--variants", nargs="+", default=["lexical", "anchored", "focused"],
                    choices=["lexical", "anchored", "focused"],
                    help="MiniCheck variants; one already in reports/inconsistency.json is not run again")
    a = ap.parse_args()
    rng = random.Random(SEED)
    items, scan, flagged = build(rng)
    for x in items:                  # the rule looks at the WHOLE results part of the paper
        x["rule"] = bool(rule_flag(x["text"], x.pop("_nums")))
    prev_path = REP / "inconsistency.json"
    prev = json.loads(prev_path.read_text(encoding="utf-8")) if prev_path.exists() else {}
    res = {"scan": scan, "rule": score(items, "rule")}
    names = {"lexical": "minicheck", "anchored": "minicheck_anchored", "focused": "minicheck_focused"}
    for v in a.variants if a.minicheck else []:
        key = names[v]
        if key in prev:              # already measured on the same frozen items: reuse, do not pay again
            res[key], res[f"rule_or_{key}"] = prev[key], prev.get(f"rule_or_{key}")
            continue
        for i, x in enumerate(items, 1):
            if v == "lexical":
                x[key] = not V.minicheck(x["evidence"], x["text"])
            elif v == "anchored":
                x[key] = not V.minicheck(x["_anchored"], x["text"])
            else:
                x[key] = not all(V.minicheck(x["_anchored"], c) for c in claim_clauses(x["text"]))
            if i % 50 == 0:
                print(f"{key} {i}/{len(items)}", flush=True)
        res[key] = score(items, key)
        for x in items:
            x[f"rule_or_{key}"] = x["rule"] or x[key]
        res[f"rule_or_{key}"] = score(items, f"rule_or_{key}")
    for k in ("minicheck", "minicheck_anchored", "minicheck_focused"):   # keep variants not asked this time
        if k in prev and k not in res:
            res[k], res[f"rule_or_{k}"] = prev[k], prev.get(f"rule_or_{k}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "perturbations.jsonl").open("w", encoding="utf-8") as f:
        for x in items:
            f.write(json.dumps({k: v for k, v in x.items() if k in ("paper_id", "kind", "text", "change", "original",
                                                                    "inconsistent", "evidence")}, ensure_ascii=False) + "\n")
    sheet = OUT_DIR / "sheet_human.csv"
    sample = random.Random(SEED).sample(flagged, min(N_SHEET, len(flagged)))
    if not sheet.exists():           # never overwrite a sheet a human may have started filling
        with sheet.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, ["n", "paper_id", "title", "sentence", "numbers_missing", "closest_results_sentences", "label", "note"])
            w.writeheader()
            w.writerows({"n": i, **x, "label": "", "note": ""} for i, x in enumerate(sample, 1))
    res["sheet"] = {"file": sheet.as_posix(), "rows": len(sample), "categories": SHEET_CATEGORIES, "labels_filled": human(sheet)}
    REP.mkdir(exist_ok=True)
    (REP / "inconsistency.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    (REP / "inconsistency.md").write_text(to_md(res), encoding="utf-8")
    print(f"-> {REP / 'inconsistency.md'} ({len(items)} constructed items)")


def human(sheet: Path) -> dict:
    """Counts of the categories a human filled in (empty until someone does)."""
    if not sheet.exists():
        return {}
    out = {}
    for r in csv.DictReader(sheet.open(encoding="utf-8-sig")):
        if r.get("label", "").strip():
            out[r["label"].strip()] = out.get(r["label"].strip(), 0) + 1
    return out


def to_md(res: dict) -> str:
    s = res["scan"]
    md = ["# Abstract vs results inconsistency (Gold)", "",
          "## Real corpus scan (rule detector)", "",
          f"- {s['papers']} structured papers; {s['papers_with_abstract_numbers']} have claim numbers in their abstract "
          f"({s['abstract_numbers']} numbers in {s['sentences_with_numbers']} sentences).",
          f"- Found in the results part (rounding / percent tolerated): {s['found']} of {s['abstract_numbers']} "
          f"({s['found'] / max(1, s['abstract_numbers']):.1%}).",
          f"- Flagged: {s['sentences_flagged']} sentences in {s['papers_flagged']} papers. A flag means 'not found in the parsed "
          "text', not 'false': tables are not parsed (images), and some abstract numbers are computed from the body (a gain = "
          "the difference of two table cells).",
          f"- Human check: `{res['sheet']['file']}`, {res['sheet']['rows']} flagged sentences, label column empty, categories: "
          f"{res['sheet']['categories']}. Filled so far: {res['sheet']['labels_filled'] or 'none'}.", "",
          "## Constructed perturbations (labels by construction)", "",
          "Same abstract sentences in three versions (original, one number changed, one comparison word flipped); evidence = "
          "5 results sentences chosen with the original sentence (closest ones, or anchored on its numbers first).", "",
          "| Detector | Original flagged (false alarm) | Number changed: detected | Direction flipped: detected | Balanced accuracy | Precision |",
          "| --- | --- | --- | --- | --- | --- |"]
    labels = {"rule": "rule", "minicheck": "MiniCheck, closest evidence", "rule_or_minicheck": "rule or MiniCheck (closest)",
              "minicheck_anchored": "MiniCheck, anchored evidence", "rule_or_minicheck_anchored": "rule or MiniCheck (anchored)",
              "minicheck_focused": "MiniCheck, anchored + claim clauses",
              "rule_or_minicheck_focused": "rule or MiniCheck (anchored + clauses)"}
    for k in labels:
        if res.get(k):
            r = res[k]
            md.append(f"| {labels[k]} | {r['original']['flagged']}/{r['original']['n']} | {r['number']['flagged']}/{r['number']['n']} | "
                      f"{r['direction']['flagged']}/{r['direction']['n']} | {r['overall']['balanced_accuracy']} | {r['overall']['precision']} |")
    if "minicheck" not in res:
        md += ["", "MiniCheck rows: run `python -m scilit.evaluation.inconsistency --minicheck` (Ollama)."]
    md += ["", "Variants: 'closest evidence' was the first design; 'anchored' and 'claim clauses' were added after it flagged "
           "most correct sentences, and are measured on the same frozen items (no item was changed to fit them).",
           "", "Reading: the rule detector cannot see a flipped direction by design (no number changes); MiniCheck is "
           "the semantic check. The original sentences are consistent by selection for the rule (their numbers were found), "
           "so the rule's false alarm on them is 0 by construction, and a changed number is absent from the paper by "
           "construction: the rule's two scores here only check the code; its real false alarm rate is what the human sheet measures.", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
