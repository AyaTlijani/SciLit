"""Gold analyses: the rules they rely on, checked without any model or data folder."""
import random

from scilit.evaluation.citation_audit import audit_sentence, residual
from scilit.evaluation.coverage_bias import venue_group, year_group
from scilit.evaluation.inconsistency import matches, perturb_direction, perturb_number, rule_flag
from scilit.evaluation.robustness import typo
from scilit.evaluation.roles_errors import category


def review():
    claims = {"C1": {"paper_id": "p1", "text": "LoRA freezes the pretrained weights and trains low-rank matrices.",
                     "quotes": ["x"], "source_text": ["x"]},
              "C2": {"paper_id": "p2", "text": "Adapters insert small bottleneck layers between transformer blocks.",
                     "quotes": ["y"], "source_text": ["y"]}}
    return {"claims": claims, "cards": [{"paper_id": "p1"}, {"paper_id": "p2"}]}


def test_invented_and_misattributed_citations_are_caught():
    r = review()
    bad = audit_sentence({"text": "LoRA trains low-rank matrices.", "cites": ["C9"], "status": "not_found"}, r, {"p1", "p2"}, None)
    assert bad["invented"] == 1 and bad["bad_ref"]
    wrong = audit_sentence({"text": "Adapters insert bottleneck layers between transformer blocks.", "cites": ["C1"],
                            "status": "insufficient"}, r, {"p1", "p2"}, None)
    assert wrong["candidate"] and wrong["candidate"]["claim"] == "C2"
    good = audit_sentence({"text": "LoRA freezes the pretrained weights.", "cites": ["C1"], "status": "supported"}, r, {"p1", "p2"}, None)
    assert not good["bad_ref"] and good["candidate"] is None and good["decorative"] == 0


def test_residual_error_estimate():
    u, kept_bad = residual(0.5, 0.1, 0.1)
    assert abs(u - 0.5) < 1e-9 and 0 < kept_bad < 0.15
    assert residual(0.05, 0.1, 0.15) == (None, None)          # fewer rejections than false rejections


def test_abstract_number_matching_and_perturbations():
    body = {3.21, 0.85, 42.0}
    assert matches("3.2", body) and matches("85", body) and matches("42", body) and not matches("17.5", body)
    assert rule_flag("Our model reaches 85% accuracy and 17.5 BLEU.", body) == ["17.5"]
    rng = random.Random(0)
    t = "Our model improves accuracy by 42 points."
    new, change = perturb_number(t, body, rng)
    assert new != t and rule_flag(new, body)
    flipped, change = perturb_direction(t, rng)
    assert "degrades" in flipped and not rule_flag(flipped, body)


def test_typos_are_reproducible_and_change_the_query():
    q = "How does retrieval-augmented generation reduce hallucination?"
    a, b = typo(q, 3, random.Random(0)), typo(q, 3, random.Random(0))
    assert a == b and a != q and len(a.split()) == len(q.split())


def test_bins_and_error_categories():
    assert venue_group("Annual Meeting of the Association for Computational Linguistics (ACL)") == "ACL Anthology"
    assert venue_group("arXiv (Cornell University)") == "arXiv only" and venue_group(None) == "none"
    assert year_group(2016) == "<=2017" and year_group(2024) == "2023-2024"
    assert category("result", "method", "The dataset contains news articles.") == "no cue"
    assert category("method", "result", "It significantly outperforms all baselines.") == "misleading cue"
    assert category("result", "other", "Code is available.") == "'other' boundary"


def test_claim_clauses_and_anchored_evidence():
    from scilit.evaluation.inconsistency import anchored_evidence, claim_clauses
    s = "Our model, trained on news, improves accuracy by 4.2 points, while using half the parameters."
    c = claim_clauses(s)
    assert any("4.2" in x for x in c) and all(len(x.split()) >= 3 for x in c)
    res = ["We describe the data.", "Table 2: accuracy rises from 80.1 to 84.3 (+4.2).", "Training took a day."]
    assert anchored_evidence(s, res, k=1) == [res[1]]


def test_context_text_gives_position_and_neighbours():
    from scilit.extraction.roles import context_text
    sents = ["A.", "B.", "C."]
    assert context_text(sents, 0) == "position 1 of 3. before: none after: B."
    assert context_text(sents, 2) == "position 3 of 3. before: B. after: none"
