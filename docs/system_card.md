# System card — SciLit

**What it does.** A research question about NLP goes in; a short literature review comes out, in which every sentence
cites a paper of the corpus and has been checked against the exact source sentence. A comparison table (question,
method, results per paper) comes with it.

**Two modes, same code** (`run_review(..., bronze=True|False)`, a checkbox in the interface):

| Stage | Bronze mode (classical only) | Full mode (our additions) | Lot | Metric |
| --- | --- | --- | --- | --- |
| 0 Language | rules: Arabic script, Tunisian arabizi markers, French function words | same | E | accuracy |
| 1 Corpus (offline) | OpenAlex + arXiv, union-find dedup, 5-check PDF gate | same | A | counts per stage |
| 2 Structure (offline) | PyMuPDF layout rules, heading lexicon, pySBD, cue rules / TF-IDF roles | + SciBERT roles | B, C | macro-F1 |
| 3 Search | lexicon translation (FR/AR/TN → EN) + BM25 | BM25 + BGE-M3 → RRF → cross-encoder rerank | D | Recall@10, MRR, nDCG@10 |
| 4 Read | sentence closest to the question (BM25); out-of-scope rule (coverage) | + Qwen2.5-7B reading card per paper | E | claims supported |
| 5 Write | template "X et al. (year) report that …" + quote | + plan-then-write (Qwen) | E | sentences supported |
| 6 Verify | exact quote | IDs, authors, numbers + MiniCheck-7B | E | false acceptance |

```
question ─► language ─► [lexicon] ─► search ─► read each paper ─► write ─► verify every sentence ─► review + table
                                        ▲
             corpus ─► structure ─► passages + indexes (offline, once)
```

**Options (full mode).** `SCILIT_SEARCH=multi` (question split into sub-searches), `SCILIT_TABLES=1` (rows of the
papers' results tables as evidence), stance meter for yes/no questions (`SCILIT_STANCE=0` turns it off). Each is
measured against the system without it (`docs/model_cards.md`).

**Inputs it handles.** Questions in English, French, Arabic and Tunisian (arabizi). The corpus itself is English.

**Failure handling.** Out-of-scope questions are refused (coverage below a per-language threshold chosen on dev).
In full mode, a question with no supported claim is refused. A sentence that fails verification is removed and
shown with its reason. The API returns a readable message when Ollama is not running.

**Latency.** Bronze: about 0.3 s per review on a laptop CPU. Full mode: about 2–3 min (8 papers read one by one by a
4-bit 7B model, then MiniCheck per sentence).

**Gold evaluation.** `python -m scilit.evaluation.final_eval --gold`: citation audit (invented / unsupported / decorative
citations, coverage cost of verification), coverage bias by source, venue, year and popularity, abstract-vs-results
inconsistency, retrieval invariance to paraphrases and typos, Qwen as a judge validated against human labels, sentence-role
error analysis and a bert-base baseline, transfer and abstention by language. Quantified limits: `docs/limitations.md`.

**Limits.** 1,109 papers on 13 themes. PDF tables are dropped. Bronze translation only knows the theme vocabulary.
Part of the test labels are LLM-made (declared, checked on a human sample). See `docs/data_card.md` and
`docs/model_cards.md`; every number is in `reports/final_results.md` and `scilit/experiments.md`.
