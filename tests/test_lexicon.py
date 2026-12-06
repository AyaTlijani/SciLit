import re

import yaml

from scilit.retrieval.lexicon import ar_norm, detect_lang, lexicon, translate


def theme_vocabulary() -> set[str]:
    t = yaml.safe_load(open("configs/themes.yaml", encoding="utf-8"))
    return {w for th in t["themes"] for s in [th["name"], *th["keywords"]]
            for w in re.findall(r"[a-z0-9][a-z0-9\-]*", s.lower())}


def test_lexicon_is_built_from_the_themes_only():
    """The rule that keeps the test set out of the lexicon: every English entry is theme vocabulary."""
    vocab = theme_vocabulary()
    english = {en for lang in lexicon().values() for _, en in lang}
    outside = {en for en in english if not set(re.findall(r"[a-z0-9][a-z0-9\-]*", en)) <= vocab}
    assert not outside, f"lexicon entries outside configs/themes.yaml: {sorted(outside)}"


def test_language_rules():
    assert detect_lang("How does retrieval-augmented generation reduce hallucination?") == "EN"
    assert detect_lang("Comment la génération augmentée réduit-elle les hallucinations ?") == "FR"
    assert detect_lang("كيف يقلل التوليد المعزز بالاسترجاع من الهلوسة؟") == "AR"
    assert detect_lang("kifech el RAG tna9as mel hallucination?") == "TN"
    assert detect_lang("Comparison of word2vec and GloVe") == "EN"      # word2vec is not arabizi


def test_translation_keeps_names_and_translates_terms():
    r = translate("Comparaison des plongements de mots word2vec et GloVe")
    assert r["lang"] == "FR"
    assert "word embeddings" in r["query"] and "word2vec" in r["query"] and "glove" in r["query"]
    assert translate("What is BPE?")["query"] == "What is BPE?"              # English is unchanged


def test_arabic_light_stemming():
    assert ar_norm("والنماذج") == ar_norm("نماذج")
    assert ar_norm("اللغوية") == ar_norm("لغوي")


def test_untranslated_arabic_words_are_counted():
    r = translate("ما هي عاصمة أستراليا؟")
    assert r["lang"] == "AR" and r["unknown"]                              # they lower the scope coverage
