"""
SciLit - generation/stance.py
Stance meter: for a yes/no research question, where does each paper stand?

"Does chain-of-thought prompting improve reasoning in LLMs?" has an answer per paper: supports, contradicts,
mixed, or no answer. Counting them gives the reader the state of the evidence at a glance (the idea of the
Consensus Meter), and every count is traceable to verified claims.

  1 the question   Qwen (temperature 0, JSON schema) decides whether it is a yes/no question and, if so,
                   restates it as a statement to test ("Chain-of-thought prompting improves reasoning").
                   Open questions ("How does X work?") get no meter. Cached per question
  2 per paper      only papers judged relevant with at least one VERIFIED claim; Qwen sees the statement
                   and that paper's verified claims (never the raw text) and answers
                   supports / contradicts / mixed / no answer + the claim IDs it relies on (an enum:
                   it can only point to the paper's own verified claims)
  3 the meter      counts per stance; a stance without evidence claims is counted as "no answer"

Evaluated by `python -m scilit.evaluation.stance_eval`: stance per paper vs labels, against the
majority-class baseline. Turned off with SCILIT_STANCE=0.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from scilit.generation.llm import MODEL, ollama

ENABLED = os.environ.get("SCILIT_STANCE", "1") != "0"
STANCES = ["supports", "contradicts", "mixed", "no answer"]
CACHE = Path("data/cache/stance_questions.json")

QUESTION_SCHEMA = {"type": "object", "required": ["yes_no", "statement"], "properties": {
    "yes_no": {"type": "boolean"}, "statement": {"type": "string"}}}
QUESTION_PROMPT = """Research question: "{q}"

1. "yes_no": true if the question can be answered by yes or no (for example "Does X improve Y?",
   "Is X better than Y?", "Can X replace Y?"), false for open questions ("How does X work?",
   "What are the methods for X?", a topic without a question).
2. "statement": if yes_no is true, the question restated as one English statement that a paper could
   support or contradict ("X improves Y"); otherwise an empty string."""

PAPER_PROMPT = """Statement: "{s}"

Verified claims from ONE paper:
{claims}

Does this paper support the statement, contradict it, give a mixed answer (support in some conditions,
not in others), or not answer it? Answer only from these claims, and list in "evidence" the IDs of the
claims your answer relies on."""


def paper_schema(ids: list[str]) -> dict:
    return {"type": "object", "required": ["stance", "evidence"], "properties": {
        "stance": {"type": "string", "enum": STANCES},
        "evidence": {"type": "array", "maxItems": 4, "items": {"type": "string", "enum": ids}}}}


def question(q: str, model: str = MODEL) -> dict:
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    key = f"{model}|{q.strip()}"
    if key not in cache:
        out = ollama(QUESTION_PROMPT.format(q=q), QUESTION_SCHEMA, model)
        cache[key] = {"yes_no": bool(out.get("yes_no")), "statement": out.get("statement", "").strip()}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache[key]


def paper_stance(statement: str, claims: dict[str, str], model: str = MODEL) -> dict:
    """claims: {claim id: text} of one paper, all verified."""
    out = ollama(PAPER_PROMPT.format(s=statement, claims="\n".join(f"[{i}] {t}" for i, t in claims.items())),
                 paper_schema(list(claims)), model)
    evidence = [e for e in dict.fromkeys(out.get("evidence", [])) if e in claims]
    stance = out.get("stance") if out.get("stance") in STANCES else "no answer"
    if not evidence:
        stance = "no answer"
    return {"stance": stance, "evidence": evidence}


def meter(query: str, claims: dict, model: str = MODEL) -> dict | None:
    """claims: the review's verified claim index (review.claim_index). None for an open question."""
    q = question(query, model)
    if not q["yes_no"] or not q["statement"]:
        return None
    by_paper: dict[str, dict] = {}
    for cid, c in claims.items():
        by_paper.setdefault(c["paper_id"], {"title": c["title"], "claims": {}})["claims"][cid] = c["text"]
    papers = [{"paper_id": pid, "title": p["title"], **paper_stance(q["statement"], p["claims"], model)}
              for pid, p in by_paper.items()]
    return {"statement": q["statement"], "papers": papers,
            "counts": {s: sum(p["stance"] == s for p in papers) for s in STANCES}}
