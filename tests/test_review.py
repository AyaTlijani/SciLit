from scilit.evaluation.bronze_eval import balanced, pick_threshold
from scilit.generation.review import lower_first, template_synthesis, title


def test_template_cites_every_claim_and_keeps_acronyms():
    claims = {"C1": {"label": "Hu", "year": 2021, "text": "LoRA freezes the weights."}}
    s = template_synthesis(claims)[0][0]
    assert s["cites"] == ["C1"] and s["text"] == "Hu et al. (2021) report that LoRA freezes the weights."
    assert lower_first("We propose X") == "we propose X" and lower_first("GPT-3 is large") == "GPT-3 is large"
    assert title("performance_improvement") == "Performance improvement"


def test_scope_threshold_is_the_middle_of_the_widest_gap():
    t, acc = pick_threshold([0.8, 0.9, 1.0], [0.1, 0.2])
    assert acc == 1.0 and 0.2 < t < 0.8
    assert balanced([0.8], [0.1], t) == 1.0
