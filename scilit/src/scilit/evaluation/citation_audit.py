"""
SciLit - evaluation/citation_audit.py
Gold: audit of the references in the generated reviews, and the research question of the project:

    Does sentence-by-sentence verification remove invented citations, and at what cost in coverage?

Input: the saved review runs (data/eval_runs/<tag>/), nothing is generated again. Every sentence the
synthesis DRAFTED is kept in a run with its verifier status, so the same reviews can be audited
before verification (every drafted sentence) and after it (only the supported sentences are shown).

Chain checked for every citation  sentence -> claim ID -> reading-card claim -> source sentences -> paper
  invented ID         the cited claim ID does not exist in the review                    (not_found)
  paper not retrieved the claim belongs to a paper that was not among the 8 retrieved ones
  paper not in corpus the paper ID is not in data/raw/articles.jsonl (no DOI / arXiv / OpenAlex record)
  quote not in paper  a source sentence of the claim is not, word for word, in the parsed PDF
                      (data/parsed/documents.jsonl; skipped if the file is absent)
  name misattributed  the sentence names an author who is not an author of a cited paper (verify.py, check 2)
  unsupported         the cited sources do not support the sentence (MiniCheck / DeBERTa verdict of the run)
  decorative          the cited claim shares no content word with the sentence (it supports nothing in it)
  misattribution candidate  an unsupported sentence shares MORE content words with a claim of another
                      paper of the same review than with any claim it cites (it likely says what another
                      paper says). Lexical: a candidate list, not a verdict. With --minicheck, MiniCheck
                      checks the sentence against that other paper's sources: "confirmed" = supported there
Course metric "references existing and supporting the sentence": share of sentences whose every citation
exists AND whose cited sources support the sentence. After verification it is 1 by construction for the
verifier, so the report also gives the rate corrected by the verifier's measured errors (verifier test set,
reports/verifier_eval_chatgpt.json): with r the rejection rate, FA the false acceptance and FR the false
rejection rate, the share u of truly unsupported drafted sentences is (r - FR) / (1 - FA - FR), and the share
of the kept sentences that are truly unsupported is FA*u / (FA*u + (1-FR)*(1-u)).

Coverage cost: verified claims available -> cited by the draft -> cited by a kept sentence; papers with a
verified claim -> cited by the draft -> cited by a kept sentence; words drafted -> words kept.
Paired bootstrap (10,000 resamples over questions) for plan vs single on the kept-claim coverage.

Output: reports/citation_audit.md, reports/citation_audit.json, reports/citation_audit_candidates.csv
Usage : python -m scilit.evaluation.citation_audit                    # CPU, a few seconds
        python -m scilit.evaluation.citation_audit --minicheck        # + MiniCheck on the candidates (Ollama)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

from scilit.generation import verify as V

RUNS, REP = Path("data/eval_runs"), Path("reports")
ARTICLES, DOCS = Path("data/raw/articles.jsonl"), Path("data/parsed/documents.jsonl")
VERIFIER_EVAL = REP / "verifier_eval_chatgpt.json"
# (tag, label) in report order; a missing run is skipped
CONFIGS = [("final_test", "plan + MiniCheck (test)"), ("final_test_single", "single call + MiniCheck (test)"),
           ("final_heldout", "plan + MiniCheck (held-out)"), ("final_heldout_single", "single call + MiniCheck (held-out)"),
           ("test_template", "template + DeBERTa (test, earlier reading)"),
           ("heldout_template", "template + DeBERTa (held-out, earlier reading)")]
PAIRS = [("final_test", "final_test_single"), ("final_heldout", "final_heldout_single")]
STOP = set("""the a an and or of to in on for with by from as at is are was were be been being this that these those it its
their they them we our authors paper study work which who whose than then also such can may more most other
into over under between both each when while not no only via using used use based show shows find finds""".split())


def content(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9\-]+", text.lower()) if len(w) > 2 and w not in STOP}


def load(tag: str) -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((RUNS / tag).glob("[qh]*.json"))]


def corpus_ids() -> set[str]:
    return {json.loads(l)["id"] for l in ARTICLES.open(encoding="utf-8")} if ARTICLES.exists() else set()


def paper_texts(ids: set[str]) -> dict[str, str] | None:
    """Flattened text of the parsed PDFs of the papers cited (None if documents.jsonl is absent)."""
    if not DOCS.exists():
        return None
    out = {}
    with DOCS.open("rb") as f:
        for line in f:
            m = re.match(rb'\{"id": "([^"]+)"', line)
            if m and m.group(1).decode() in ids:
                d = json.loads(line)
                out[d["id"]] = norm(" ".join(s["text"] for sec in d["sections"] for s in sec["sentences"]))
    return out


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", V.fold(t)).strip()


def audit_sentence(s: dict, r: dict, corpus: set[str], texts: dict | None) -> dict:
    claims, retrieved = r["claims"], {c["paper_id"] for c in r["cards"]}
    words = content(s["text"])
    cites = []
    for cid in s["cites"]:
        c = claims.get(cid)
        if c is None:
            cites.append({"id": cid, "invented": True})
            continue
        quotes_ok = None if texts is None or c["paper_id"] not in texts else \
            all(norm(q) in texts[c["paper_id"]] for q in c["quotes"])
        cites.append({"id": cid, "invented": False, "paper": c["paper_id"],
                      "not_retrieved": c["paper_id"] not in retrieved, "not_in_corpus": bool(corpus) and c["paper_id"] not in corpus,
                      "quote_missing": quotes_ok is False, "overlap": len(words & content(c["text"]))})
    ok = [c for c in cites if not c["invented"]]
    bad_ref = any(c["invented"] or c["not_retrieved"] or c["not_in_corpus"] or c["quote_missing"] for c in cites) or not cites
    best_cited = max((c["overlap"] for c in ok), default=0)
    cited_papers = {c["paper"] for c in ok}
    other = [(len(words & content(c["text"])), cid, c) for cid, c in claims.items()
             if c["paper_id"] not in cited_papers]
    cand = None
    if s["status"] != "supported" and other:
        n, cid, c = max(other, key=lambda x: x[0])
        if n >= 3 and n > best_cited:
            cand = {"claim": cid, "paper": c["paper_id"], "overlap": n, "cited_overlap": best_cited}
    return {"supported": s["status"] == "supported", "status": s["status"], "n_cites": len(cites),
            "invented": sum(c["invented"] for c in cites), "not_retrieved": sum(c.get("not_retrieved", False) for c in ok),
            "not_in_corpus": sum(c.get("not_in_corpus", False) for c in ok), "quote_missing": sum(c.get("quote_missing", False) for c in ok),
            "decorative": sum(c["overlap"] == 0 for c in ok), "bad_ref": bad_ref,
            "name_misattributed": s["status"] == "misattributed", "candidate": cand,
            "claims": {c["id"] for c in ok}, "papers": cited_papers, "words": len(s["text"].split())}


def audit_run(r: dict, corpus: set[str], texts: dict | None) -> dict:
    sents = [audit_sentence(s, r, corpus, texts) for s in r["sentences"]]
    kept = [a for a in sents if a["supported"]]
    avail_claims = set(r["claims"])
    avail_papers = {c["paper_id"] for c in r["claims"].values()}
    u = lambda xs, k: set().union(*(a[k] for a in xs)) if xs else set()
    reader = [c for card in r["cards"] for c in card["claims"]]
    return {"qid": r.get("qid"), "sents": sents, "kept": kept, "reader_claims": len(reader),
            "reader_kept": sum(c["status"] == "supported" for c in reader),
            "claims_avail": len(avail_claims), "claims_draft": len(u(sents, "claims") & avail_claims),
            "claims_kept": len(u(kept, "claims") & avail_claims),
            "papers_avail": len(avail_papers), "papers_draft": len(u(sents, "papers")), "papers_kept": len(u(kept, "papers")),
            "words_draft": sum(a["words"] for a in sents), "words_kept": sum(a["words"] for a in kept)}


def verifier_rates(name: str) -> tuple[float, float] | None:
    if not VERIFIER_EVAL.exists():
        return None
    d = json.loads(VERIFIER_EVAL.read_text(encoding="utf-8"))
    v = d.get(f"{name}@0.5") or d.get(name)
    return (v["false_acceptance"], v["false_rejection"]) if v else None


def residual(reject_rate: float, fa: float, fr: float) -> tuple[float, float] | tuple[None, None]:
    """(estimated share of drafted sentences truly unsupported, estimated share of KEPT ones truly unsupported).
    Not identifiable when the run rejects FEWER sentences than the verifier wrongly rejects on its test set
    (the test set's error rates do not transfer to this run): (None, None)."""
    if reject_rate < fr:
        return None, None
    u = min(1.0, (reject_rate - fr) / (1 - fa - fr))
    acc_bad, acc_good = fa * u, (1 - fr) * (1 - u)
    return u, (acc_bad / (acc_bad + acc_good) if acc_bad + acc_good else 0.0)


def summarise(runs: list[dict], verifier: str) -> dict:
    S = [a for r in runs for a in r["sents"]]
    K = [a for r in runs for a in r["kept"]]
    cites = lambda xs: sum(a["n_cites"] for a in xs)
    rate = lambda n, d: round(n / d, 3) if d else float("nan")
    out = {"questions": len(runs), "reader_claims_drafted": sum(r["reader_claims"] for r in runs),
           "reader_claims_kept": sum(r["reader_kept"] for r in runs), "sentences_drafted": len(S), "sentences_kept": len(K),
           "citations_drafted": cites(S), "citations_kept": cites(K)}
    for k in ("invented", "not_retrieved", "not_in_corpus", "quote_missing", "decorative"):
        out[f"{k}_draft"] = sum(a[k] for a in S)
        out[f"{k}_kept"] = sum(a[k] for a in K)
    out["name_misattributed_draft"] = sum(a["name_misattributed"] for a in S)
    out["unsupported_draft"] = rate(sum(not a["supported"] for a in S), len(S))
    out["refs_exist_and_support_draft"] = rate(sum(a["supported"] and not a["bad_ref"] for a in S), len(S))
    out["refs_exist_and_support_kept"] = rate(sum(not a["bad_ref"] for a in K), len(K))
    out["candidates_draft"] = sum(a["candidate"] is not None for a in S)
    out["candidates_kept"] = sum(a["candidate"] is not None for a in K)
    vr = verifier_rates(verifier)
    if vr and S:
        u, res = residual(1 - len(K) / len(S), *vr)
        out.update(verifier_fa=vr[0], verifier_fr=vr[1],
                   est_truly_unsupported_draft=None if u is None else round(u, 3),
                   est_truly_unsupported_kept=None if res is None else round(res, 3),
                   est_refs_support_kept=None if res is None else round(1 - res, 3))
    for k in ("claims", "papers", "words"):
        a, d, kp = (sum(r[f"{k}_avail"] for r in runs) if k != "words" else None,
                    sum(r[f"{k}_draft"] for r in runs), sum(r[f"{k}_kept"] for r in runs))
        out[f"{k}_draft"], out[f"{k}_kept"] = d, kp
        if a is not None:
            out[f"{k}_avail"] = a
            out[f"{k}_coverage_draft"], out[f"{k}_coverage_kept"] = rate(d, a), rate(kp, a)
        out[f"{k}_lost_by_verification"] = rate(d - kp, d)
    return out


def per_q_coverage(runs: list[dict]) -> dict[str, float]:
    return {r["qid"]: r["claims_kept"] / r["claims_avail"] for r in runs if r["claims_avail"]}


def bootstrap(a: dict, b: dict, n: int = 10000, seed: int = 0) -> tuple[float, float]:
    q = sorted(set(a) & set(b))
    d = np.array([a[k] - b[k] for k in q])
    if not len(d):
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    p = 2 * min((means <= 0).mean(), (means >= 0).mean())
    return round(float(d.mean()), 3), round(float(min(p, 1.0)), 4)


def confirm(cands: list[dict]) -> None:
    """MiniCheck: is the sentence supported by the sources of the OTHER paper's claim? (Ollama)"""
    for c in cands:
        c["confirmed"] = V.minicheck(c["other_sources"], V.strip_attribution(c["sentence"]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minicheck", action="store_true", help="check the misattribution candidates with MiniCheck (Ollama)")
    a = ap.parse_args()
    corpus = corpus_ids()
    present = [(t, l) for t, l in CONFIGS if (RUNS / t).exists()]
    raw = {t: load(t) for t, _ in present}
    cited = {c["paper_id"] for rs in raw.values() for r in rs for c in r["claims"].values()}
    texts = paper_texts(cited)
    res, cand_rows = {}, []
    for tag, label in present:
        verifier = json.loads((RUNS / tag / "config.json").read_text(encoding="utf-8")).get("verifier", "minicheck") \
            if (RUNS / tag / "config.json").exists() else raw[tag][0].get("verifier", "minicheck")
        runs = [audit_run(r, corpus, texts) for r in raw[tag]]
        res[tag] = {"label": label, "verifier": verifier, **summarise(runs, verifier), "_per_q": per_q_coverage(runs)}
        for r, rr in zip(raw[tag], runs):
            for s, aud in zip(r["sentences"], rr["sents"]):
                if aud["candidate"]:
                    oc = r["claims"][aud["candidate"]["claim"]]
                    cand_rows.append({"run": tag, "qid": r.get("qid"), "sentence": s["text"], "status": s["status"],
                                      "cites": " ".join(s["cites"]), "other_claim": aud["candidate"]["claim"],
                                      "other_claim_text": oc["text"], "other_paper": oc["title"],
                                      "overlap_other": aud["candidate"]["overlap"], "overlap_cited": aud["candidate"]["cited_overlap"],
                                      "other_sources": oc["source_text"]})
    if a.minicheck:
        confirm(cand_rows)
        for tag in res:
            rows = [c for c in cand_rows if c["run"] == tag]
            res[tag]["candidates_confirmed"] = sum(c["confirmed"] for c in rows)
    tests = {f"{x} vs {y}": bootstrap(res[x]["_per_q"], res[y]["_per_q"]) for x, y in PAIRS if x in res and y in res}
    REP.mkdir(exist_ok=True)
    (REP / "citation_audit.json").write_text(json.dumps({"runs": {k: {kk: vv for kk, vv in v.items() if kk != "_per_q"}
                                                                  for k, v in res.items()},
                                                         "bootstrap_claims_kept": tests,
                                                         "documents_checked": texts is not None},
                                                        indent=1, ensure_ascii=False), encoding="utf-8")
    with (REP / "citation_audit_candidates.csv").open("w", encoding="utf-8-sig", newline="") as f:
        cols = ["run", "qid", "status", "sentence", "cites", "other_claim", "other_claim_text", "other_paper",
                "overlap_other", "overlap_cited"] + (["confirmed"] if a.minicheck else []) + ["human_label"]
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows({**c, "human_label": ""} for c in cand_rows)
    (REP / "citation_audit.md").write_text(to_md(res, tests, texts is not None, a.minicheck), encoding="utf-8")
    print(f"-> {REP / 'citation_audit.md'} ({len(cand_rows)} misattribution candidates)")


def to_md(res: dict, tests: dict, docs: bool, mc: bool) -> str:
    f = lambda x: "—" if x is None or (isinstance(x, float) and x != x) else f"{x:.3f}" if isinstance(x, float) else str(x)
    tags = list(res)
    row = lambda name, key: f"| {name} | " + " | ".join(f(res[t].get(key)) for t in tags) + " |"
    md = ["# Citation audit (Gold)", "",
          "Research question: does sentence-by-sentence verification remove invented citations, and at what cost in coverage?",
          "", "Computed from the saved runs (`data/eval_runs/`), nothing generated again. *Draft* = every sentence the "
          "synthesis wrote; *kept* = the sentences the verifier accepted (what the user sees). "
          f"Quotes checked against the parsed PDFs: {'yes' if docs else 'no (documents.jsonl absent)'}.", "",
          "## References", "", "| | " + " | ".join(res[t]["label"] for t in tags) + " |", "| --- |" + " --- |" * len(tags),
          row("questions", "questions"), row("reading-card claims drafted (stage 1)", "reader_claims_drafted"),
          row("reading-card claims verified (stage 1)", "reader_claims_kept"), row("sentences drafted", "sentences_drafted"), row("sentences kept", "sentences_kept"),
          row("citations drafted", "citations_drafted"), row("citations kept", "citations_kept"),
          row("invented claim IDs (draft)", "invented_draft"), row("papers not retrieved (draft)", "not_retrieved_draft"),
          row("papers not in corpus (draft)", "not_in_corpus_draft"), row("quotes not in the PDF (draft)", "quote_missing_draft"),
          row("author names misattributed (draft)", "name_misattributed_draft"),
          row("unsupported sentences (draft)", "unsupported_draft"),
          row("refs existing + supporting (draft)", "refs_exist_and_support_draft"),
          row("refs existing + supporting (kept, verifier's view)", "refs_exist_and_support_kept"),
          row("verifier false acceptance (verifier test set)", "verifier_fa"),
          row("verifier false rejection (verifier test set)", "verifier_fr"),
          row("est. truly unsupported (draft)", "est_truly_unsupported_draft"),
          row("est. truly unsupported (kept)", "est_truly_unsupported_kept"),
          row("est. refs existing + supporting (kept)", "est_refs_support_kept"),
          row("decorative citations (draft)", "decorative_draft"), row("decorative citations (kept)", "decorative_kept"),
          row("misattribution candidates (draft)", "candidates_draft"), row("misattribution candidates (kept)", "candidates_kept")]
    if mc:
        md.append(row("candidates confirmed by MiniCheck", "candidates_confirmed"))
    md += ["", "## Coverage cost of verification", "", "| | " + " | ".join(res[t]["label"] for t in tags) + " |",
           "| --- |" + " --- |" * len(tags),
           row("verified claims available", "claims_avail"), row("claims cited (draft)", "claims_draft"),
           row("claims cited (kept)", "claims_kept"), row("claim coverage (draft)", "claims_coverage_draft"),
           row("claim coverage (kept)", "claims_coverage_kept"), row("claims lost by verification", "claims_lost_by_verification"),
           row("papers with a verified claim", "papers_avail"), row("papers cited (kept)", "papers_kept"),
           row("paper coverage (kept)", "papers_coverage_kept"), row("papers lost by verification", "papers_lost_by_verification"),
           row("words drafted", "words_draft"), row("words kept", "words_kept"), row("words lost by verification", "words_lost_by_verification"),
           "", "Paired bootstrap over questions (10,000 resamples) on the share of verified claims cited by a kept sentence:", ""]
    md += [f"- {k}: mean difference {d}, p = {p}" for k, (d, p) in tests.items()]
    md += ["", "## Reading", "",
           "- *Invented* references are impossible by construction at both levels: the reader cites sentence IDs and the "
           "single-call synthesis cites claim IDs through a JSON-schema enum, and the plan design fixes citations in code "
           "before any text exists. The audit confirms it on every drafted citation (row 'invented claim IDs'). The failure "
           "that remains is a REAL reference that does not support the sentence.",
           "- Verification removes those sentences from what the user sees; what slips through is bounded by the "
           "verifier's false acceptance, estimated in the 'est.' rows from the verifier test set (ChatGPT labels, 56 test items: "
           "a wide interval). '—' = not identifiable: the run rejects fewer sentences than the verifier wrongly "
           "rejects on its test set, so those error rates do not describe this run.",
           "- The cost is coverage: the share of verified claims and papers that no kept sentence cites any more. The "
           "single-call design pays it far more than the plan design (table above, bootstrap below it).",
           "- Misattribution candidates are lexical (`reports/citation_audit_candidates.csv`, column `human_label` left "
           "empty for a human check); with `--minicheck` they are checked against the other paper's sources.", ""]
    return "\n".join(md)


if __name__ == "__main__":
    main()
