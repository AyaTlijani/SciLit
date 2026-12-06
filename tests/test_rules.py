from scilit.corpus.chunk import MAX_WORDS, MIN_WORDS, structure_chunks
from scilit.corpus.parse_pdf import section_type
from scilit.extraction.roles import dedupe, rules_predict


def test_section_lexicon():
    assert section_type("4 Experimental Results") == "results"
    assert section_type("2 Related Work") == "related_work"
    assert section_type("Abstract") == "abstract"
    assert section_type("4 REASONING SCORER: ROSCOE") is None          # known limit: no lexicon word


def test_role_rules():
    assert rules_predict(["We propose a new tokenizer.", "Our model outperforms the baseline.",
                          "Language is complex."]) == ["objective", "result", "background"]


def test_dedupe_removes_seen_sentences():
    train = (["A b c.", "D e f."], ["method", "result"])
    dev = (["a  B c.", "New dev."], ["method", "other"])
    test = (["New dev.", "Fresh test."], ["other", "result"])
    d, t, info = dedupe(train, dev, test)
    assert d[0] == ["New dev."] and t[0] == ["Fresh test."]
    assert info["dev_removed"] == 1 and info["test_removed"] == 1


def _sent(i, p, words):
    return {"id": f"s{i}", "p": p, "text": " ".join(["w"] * words) + "."}


def test_chunks_never_cut_sentences_and_respect_sections():
    doc = {"id": "d", "title": "T", "sections": [
        {"heading": "Intro", "type": "introduction", "sentences": [_sent(1, 0, 30), _sent(2, 0, 30), _sent(3, 1, 5)]},
        {"heading": "", "type": "references", "sentences": [_sent(4, 0, 50)]},
        {"heading": "Results", "type": "results", "sentences": [_sent(i, i, 60) for i in range(5, 10)]}]}
    chunks = structure_chunks(doc)
    assert all(c["section_type"] != "references" for c in chunks)
    assert chunks[0]["header"] == "T > Intro" and chunks[0]["sentence_ids"] == ["s1", "s2", "s3"]
    ids = [s for c in chunks for s in c["sentence_ids"]]
    assert len(ids) == len(set(ids))                                   # every sentence in one chunk
    assert all(len(c["text"].split()) <= MAX_WORDS + 60 for c in chunks)
    assert MIN_WORDS < MAX_WORDS
