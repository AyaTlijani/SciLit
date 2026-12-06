import math

from scilit.evaluation.retrieval_eval import scores
from scilit.retrieval.build_index import tokenize
from scilit.retrieval.search import Searcher


def test_tokenizer_keeps_model_names_and_numbers():
    toks = tokenize("Fine-tuning GPT-3.5 and BERT-base on the 7B model")
    assert {"fine-tuning", "gpt-3.5", "bert-base", "7b"} <= set(toks)
    assert "the" not in toks and "on" not in toks


def test_rrf_uses_ranks_only():
    fused = Searcher.rrf(["a", "b", "c"], ["c", "a", "d"])
    assert fused[0] == "a"                       # 1/61 + 1/62 beats c's 1/63 + 1/61
    assert set(fused) == {"a", "b", "c", "d"}


def test_metrics():
    rel = {"p1": 2, "p2": 1, "p3": 2}
    recall, mrr, ndcg = scores(["p2", "p1", "x"], rel)
    assert recall == 0.5 and mrr == 0.5
    assert math.isclose(scores(["p1", "p3", "p2"], rel)[2], 1.0)
    assert scores([], rel) == (0.0, 0.0, 0.0)
