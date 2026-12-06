"""
SciLit - retrieval/lexicon.py
Bronze multilingual search: detect the language of a question by rules, then translate its domain terms
to English with a bilingual lexicon, so BM25 (which only matches words) can search English papers.

  1. language   by rules, no model: Arabic script -> AR; Latin text with Tunisian markers (digits used as
                letters "3", "7", "9" inside words, or Tunisian function words like "kifech", "chnowa") -> TN;
                French function words or accents -> FR; otherwise EN
  2. normalise  lower case; French without accents; Arabic: unify alef / ya / ta marbuta, drop
                diacritics and tatweel, light stemming (al-, wa-, wal-, bil-, lil- prefixes; plural suffixes)
  3. translate  longest lexicon match first (configs/lexicon_nlp.tsv, built from configs/themes.yaml
                only); Tunisian function words are dropped; Latin tokens that are not translated are
                kept as they are (names like BPE, LoRA, BERT, GPT are the same in every language)
  4. output     an English query for BM25 + the matches, shown in the Bronze trace

Usage: python -m scilit.retrieval.lexicon "Comment la génération augmentée par la recherche réduit-elle les hallucinations ?"
"""
from __future__ import annotations

import csv
import re
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

LEXICON = Path("configs/lexicon_nlp.tsv")
LANGS = ("FR", "AR", "TN")

FR_WORDS = set("""le la les un une des du de d l au aux et ou est sont pour avec dans sur par en que qui quoi
comment pourquoi quel quelle quels quelles ce cette ces leur leurs ses son sa il elle ils elles on plus moins
entre sans vers chez lors -t-il -t-elle t il elle ne pas se fait font peut peuvent""".split())
TN_WORDS = set("""kifech kifach chnowa chnoua chneya chniya 3lech 3leh 3leš ech chkoun winou wina wa9tech
bech bach besh mta3 mte3 mte3ha mta3ha fi fil fel el l w wel m3a ma3a ya3ni bel bil li elli eli illi
houa hia homa ena enti enta 3andi 3and 5ater 9adech kima zeda zada barcha chwaya mouch mech ma kan
na3mel ta3mel ya3mel n9ra nesta3mel testa3mel yesta3mel t5adem y5adem 5edma ki ken lel fel bel mel
3al 3la 3le wala walla b bla 9oddem kifeh""".split())
AR_STOP = set("""في من على إلى الى عن مع هل كيف ما ماذا لماذا متى أين اين هو هي هم هذا هذه ذلك تلك التي الذي
الذين أو او و ثم بين عند حول دون بدون مقابل باستخدام استخدام أي اي كل بعض قد لا لم لن ان أن إن كان كانت يكون
تكون عبر ضد أمام امام بها له لها لهم منها فيها عليها مثل""".split())
AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و")         # Light10-style: bi-, li- only with al-
AR_SUFFIXES = ("ات", "ون", "ين", "ان", "ها", "ة")
TOKEN = re.compile(r"[\w\-']+", re.UNICODE)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def ar_norm(word: str) -> str:
    """Arabic light stemming (in the spirit of Larkey et al., 2002): orthographic normalisation, then
    one prefix and one suffix removed when the remaining stem keeps at least 3 letters."""
    w = re.sub("[ً-ْـ]", "", word)                       # diacritics, tatweel
    w = re.sub("[إأآا]", "ا", w).replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    for p in AR_PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    if w.endswith("ية") and len(w) >= 5:
        return w[:-1]                                                # adjective -iyya -> -i (لغوية = لغوي)
    for s in AR_SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[: -len(s)]
            break
    return w.replace("ة", "ه")


def known_terms() -> set[str]:
    """English words of the lexicon (word2vec, glove, ...): a digit inside them is not arabizi."""
    return {w for _, en in lexicon()["FR"] for w in re.findall(r"[a-z0-9]+", en)} | {"word2vec", "bm25", "gpt"}


def detect_lang(text: str) -> str:
    """Rules only. Tunisian (arabizi) needs two signals: Tunisian function words, or digits used as
    letters (3 = ain, 7 = ha, 9 = qaf, 5 = kha, 2 = hamza) inside a word that is not a known term."""
    if re.search("[\u0600-\u06FF]", text):
        return "AR"
    low = text.lower()
    words = TOKEN.findall(low)
    known = known_terms()
    arabizi = sum(bool(re.fullmatch(r"[a-z]*[a-z][23579][a-z]+", w)) and w not in known for w in words)
    if sum(w in TN_WORDS for w in words) + arabizi >= 2:
        return "TN"
    if re.search("[éèêàâùûôîçœ]", low) or sum(w in FR_WORDS for w in words) >= 2:
        return "FR"
    return "EN"


def norm_tokens(text: str, lang: str) -> list[str]:
    if lang == "AR":
        return [ar_norm(t) for t in TOKEN.findall(text)]
    s = strip_accents(text.lower()).replace("'", " ").replace("’", " ")
    return [t.strip("-") for t in TOKEN.findall(s) if t.strip("-")]


@lru_cache(maxsize=1)
def lexicon() -> dict[str, list[tuple[tuple[str, ...], str]]]:
    """lang -> [(normalised variant tokens, English), ...], longest variants first."""
    out: dict[str, list] = {lang: [] for lang in LANGS}
    rows = [r for r in csv.DictReader((l for l in LEXICON.open(encoding="utf-8") if not l.startswith("#")),
                                      delimiter="\t")]
    for r in rows:
        for lang, col in (("FR", "fr"), ("AR", "ar"), ("TN", "tn")):
            for v in filter(None, (x.strip() for x in (r.get(col) or "").split("|"))):
                out[lang].append((tuple(norm_tokens(v, lang)), r["en"]))
    for lang in ("TN",):                       # Tunisian technical words are mostly French or English
        out[lang] += out["FR"]
    for lang in out:
        out[lang].sort(key=lambda x: -len(x[0]))
    return out


def translate(text: str, lang: str | None = None) -> dict:
    """{'lang', 'query' (English, for BM25), 'matches': [(source words, English)], 'unknown': Arabic
    content words left untranslated (they still count in the scope rule)}. English questions are returned
    unchanged."""
    lang = lang or detect_lang(text)
    if lang == "EN":
        return {"lang": "EN", "query": text, "matches": [], "unknown": []}
    toks, lex = norm_tokens(text, lang), lexicon()[lang]
    out, matches, unknown, i = [], [], [], 0
    ar_stop = {ar_norm(w) for w in AR_STOP}
    while i < len(toks):
        for variant, en in lex:
            n = len(variant)
            if n and tuple(toks[i:i + n]) == variant:
                out.append(en)
                matches.append((" ".join(variant), en))
                i += n
                break
        else:
            t = toks[i]
            if lang == "AR":
                if t not in ar_stop:
                    unknown.append(t)              # an Arabic content word the lexicon does not know
            elif t in FR_WORDS or t in TN_WORDS:
                pass                               # a function word: dropped
            else:
                out.append(t)                      # names, acronyms, numbers, English words in the question
            i += 1
    return {"lang": lang, "query": " ".join(out), "matches": matches, "unknown": unknown}


if __name__ == "__main__":
    r = translate(" ".join(sys.argv[1:]))
    print(f"[{r['lang']}] {r['query']}")
    for src, en in r["matches"]:
        print(f"  {src} -> {en}")
