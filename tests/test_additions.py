"""The three additions, tested without a model: the LLM call is replaced by a fixed answer."""
from scilit.corpus.tables import cells, lines_in
from scilit.generation import reader, stance
from scilit.retrieval import expand


class FakeSearcher:
    RANKS = {"q": ["a", "b", "c"], "s1": ["c", "d"], "s2": ["c", "a"], "s3": ["e"]}

    def search(self, query, k=10, method="hybrid_rerank", per_paper=1):
        return [{"rank": i + 1, "paper_id": p, "title": p.upper()} for i, p in enumerate(self.RANKS[query])]


def test_multi_search_fuses_paper_ranks(monkeypatch):
    monkeypatch.setattr(expand, "subqueries", lambda q, model=None: ["s1", "s2", "s3"])
    res = expand.multi_search(FakeSearcher(), "q", k=5)
    assert [r["paper_id"] for r in res][:2] == ["c", "a"]          # found by 3 lists, then by 2
    assert [r["rank"] for r in res] == [1, 2, 3, 4, 5]


def test_stance_without_evidence_is_no_answer(monkeypatch):
    monkeypatch.setattr(stance, "ollama", lambda p, s, m=None: {"stance": "supports", "evidence": []})
    assert stance.paper_stance("X improves Y", {"C1": "X improves Y by 3 points"})["stance"] == "no answer"
    monkeypatch.setattr(stance, "ollama", lambda p, s, m=None: {"stance": "contradicts", "evidence": ["C1", "C9"]})
    assert stance.paper_stance("X improves Y", {"C1": "X does not help"}) == {"stance": "contradicts", "evidence": ["C1"]}


def test_open_question_gets_no_meter(monkeypatch, tmp_path):
    monkeypatch.setattr(stance, "CACHE", tmp_path / "c.json")
    monkeypatch.setattr(stance, "ollama", lambda p, s, m=None: {"yes_no": False, "statement": ""})
    assert stance.meter("How does BPE work?", {"C1": {"paper_id": "p", "title": "T", "text": "x"}}) is None


def test_table_words_become_rows_and_cells():
    # (x0, y0, x1, y1, word): a header line and one data line, numbers kept whole
    words = [(10, 10, 40, 20, "Model"), (60, 10, 80, 20, "F1"), (10, 30, 40, 40, "BERT"), (60, 30, 80, 40, "71.3")]
    lines = lines_in(words, (0, 0, 100, 50))
    assert [cells(line) for line in lines] == [["Model", "F1"], ["BERT", "71.3"]]


def test_table_rows_are_picked_by_shared_words(monkeypatch):
    monkeypatch.setattr(reader, "tables", lambda: {"p": [{"caption": "Results on SQuAD", "header": "Model | F1",
        "rows": [{"id": "t2r1", "text": "Table 2 (Results on SQuAD): BERT | 88.5"}]}]})
    rows = reader.table_rows("BERT accuracy on SQuAD", "p")
    assert rows == [("t2r1", "Table 2 (Results on SQuAD): BERT | 88.5", "Columns: Model | F1")]
    assert reader.table_rows("speech recognition", "p") == []
