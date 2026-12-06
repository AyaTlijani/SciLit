# SciLit

**A literature-review assistant for NLP research that only writes what it can prove.**

Ask a research question, in English, French, Arabic or Tunisian. SciLit finds the relevant papers in a corpus of
1,109 NLP papers, reads each one, writes a short review, and checks every sentence against the original text. A
sentence the sources do not support is removed, and every remaining sentence links back to the exact sentence in
the PDF.

Everything runs locally, with open models only.

## Run the demo (one command)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1     # Windows
bash scripts/demo.sh                                           # Linux / macOS
```

It installs SciLit in `.venv`, checks that the frozen test files are unchanged, and opens http://127.0.0.1:8000.
Tick **Mode Bronze** for the classical pipeline (no model, under a second, every step shown). The full mode also
needs [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5:7b
ollama pull bespoke-minicheck
```

## Two modes, one pipeline

| Step | Bronze mode: classical components only | Full mode: our additions |
| --- | --- | --- |
| 0. Language | rules: script, Tunisian arabizi markers, French function words | same |
| 1. Search | domain terms translated to English with a lexicon, then BM25 | BM25 + BGE-M3 dense search, RRF fusion, bge-reranker-v2-m3 |
| 2. Read | the sentence of each paper closest to the question; out-of-scope questions refused | Qwen2.5-7B writes a reading card per paper: relevance + up to 4 claims with their source sentence IDs |
| 3. Write | template: "Surname et al. (year) report that …" + the quoted sentence | plan-then-write: every claim assigned to a point, one sentence per point, citations fixed before writing |
| 4. Verify | the sentence must appear word for word in its source | source exists, right authors, every number in the source, MiniCheck-7B fact checker |
| Table | sentence roles by cue rules | sentence roles by fine-tuned SciBERT |
| Options | — | `SCILIT_SEARCH=multi`: the question split into 3 sub-searches by Qwen, fused with RRF · `SCILIT_TABLES=1`: rows of the papers' results tables as evidence · stance meter for yes/no questions (on by default, `SCILIT_STANCE=0` to turn off) |

The corpus (built once): OpenAlex + arXiv metadata, deduplication, a five-check PDF quality gate, our own layout-aware
PyMuPDF parser (sections, sentences with IDs, references, citations) and paragraph chunks with a
"Title > Section" header.

## Results

Every number comes from `python -m scilit.evaluation.final_eval` (→ `reports/final_results.md`) on frozen test files.

**Bronze components** (`reports/bronze_eval.md`)

| Component | Baseline | Bronze |
| --- | --- | --- |
| Retrieval EN, Recall@10 / MRR (30 questions) | random 0.009 / 0.030 | BM25 **0.652 / 0.950** |
| Retrieval FR / AR / TN, Recall@10 | BM25 alone 0.047 / 0.057 / 0.187 | lexicon + BM25 **0.483 / 0.352 / 0.469** |
| Language identification (120 questions) | majority 0.25 | rules **0.958** |
| Section types, macro-F1 (75 headings) | majority 0.025 | rules **0.779** (dev 0.789) |
| Sentence roles, macro-F1 (1,135 sentences) | majority 0.095 | rules 0.357, TF-IDF **0.691** |
| Template review: references that exist | — | **100 %** |
| Out-of-scope rule, balanced accuracy | always answer 0.50 | **0.90** |

**Additions** (`reports/retrieval_eval.md`, `review_eval.md`, `roles_results.json`, `citfunc_results.json`,
`verifier_eval_chatgpt.md`)

| What | Data | Result |
| --- | --- | --- |
| Retrieval, hybrid + rerank | 30 test questions | Recall@10 EN 0.684 (BM25 0.652, not significant, p = 0.42), FR 0.486 |
| Sentence roles, SciBERT | CSAbstruct, deduplicated | macro-F1 **0.749 ± 0.005** vs TF-IDF 0.691 (p ≤ 0.001) |
| Reproduction: citation function | SciCite | SciBERT **0.855 ± 0.017**, published 0.8549 |
| Review sentences supported | 30 test + 12 held-out questions | plan-then-write **95 % / 93 %** vs single call 53 % / 68 %, same reading cards (p < 0.001) |
| Verifier | 56 test items of a 113-item set | MiniCheck balanced accuracy **0.88**, false acceptance 8 % (DeBERTa 0.62, 33 %) |
| Final system with MiniCheck | 30 test + 12 held-out | 92 % / 92 % of sentences supported |

How it was measured: tune on dev, measure once on test; three seeds and paired bootstrap for the classifiers; the
review designs are compared on identical saved reading cards; 12.7 % of the CSAbstruct test set also appears in its
train set and was removed. Labels made by an LLM are declared (`AI_USAGE.md`, `docs/data_card.md`).

## Additions after the Bronze review

Each one is measured against the system without it, on the same questions (`final_eval` flags above).

| Addition | Why | How it is measured |
| --- | --- | --- |
| Multi-query search (`retrieval/expand.py`) | a question mixes several needs; one search misses papers that answer one part | Recall@10 / nDCG@10 vs hybrid + rerank, 30 questions × 4 languages, paired bootstrap (`retrieval_eval --multi`) |
| PDF tables (`corpus/tables.py`) | results reported only in tables were invisible | extraction counts (`reports/tables_report.md`); review with table rows vs without: sentences supported, claims citing a table (`review_eval compare`) |
| Stance meter (`generation/stance.py`) | for a yes/no question, how many papers support, contradict, or are mixed | per-paper stance vs labels, against the majority class (`stance_eval`) |

## Gold: does verification work, and what does it cost?

Research question: **does sentence-by-sentence verification remove invented citations, and at what cost in coverage?**
Measured on the saved final runs, nothing generated again (`python -m scilit.evaluation.final_eval --gold`).

| Analysis | Script → report | Result so far |
| --- | --- | --- |
| Citation audit | `citation_audit` → `reports/citation_audit.md` | 0 invented references in 1,202 drafted citations; unsupported before verification: plan-then-write 10 %, single call 57 %; claims lost by verification 10 % vs 42 % (p < 0.001) |
| Coverage bias | `coverage_bias` → `reports/coverage_bias.md` | cited papers = retrieved papers on source, venue, year, popularity (p ≥ 0.17); retrieval leans to cited papers (median citations 61 vs 40 in the corpus) |
| Abstract vs results | `inconsistency` → `reports/inconsistency.md` | 62 % of abstract numbers found in the results text; rule: 148/150 changed numbers, no false alarm; MiniCheck: 97 % of flipped directions but 71 % false alarms; anchored evidence: 65 % (exp_032) |
| Invariance (INV) | `robustness` → `reports/robustness.md` | with 3 typos BM25 keeps 45 % of its top 10, hybrid + rerank 59 %; nDCG@10 loss −0.32 vs −0.13 |
| LLM judge | `llm_judge` → `reports/llm_judge.md` | Qwen kappa 0.39 with the human vs 0.64 for ChatGPT: not used as an annotator (rule fixed before the run) |
| Sentence-role errors, bert-base baseline | `roles_errors`, `roles --bert-base` | 288 SciBERT errors categorised, 54 % with no role cue; bert-base 0.728 vs SciBERT 0.749 (p = 0.09); reading the neighbouring sentences: **0.794** (p = 0.001), 'no cue' errors 156 → 107 |
| Languages | `language_eval` → `reports/language_eval.md` | Recall@10 kept vs English: FR 71 %, AR 61 %, TN 67 % (multi-query 91 / 80 / 86 %) |
| Limitations | `limitations` → `docs/limitations.md` | written from the reports, never by hand |

Sheets left for a human (label column empty, never filled automatically): `labels/inconsistency/sheet_human.csv`,
`labels/judge/sheet_teacher.csv` (created by the judge run), `reports/roles_errors.csv`,
`reports/citation_audit_candidates.csv`, `labels/verify/sheet_A.csv` / `sheet_B.csv`.

## Reproduce the numbers

```bash
python -m scilit.evaluation.final_eval --bronze-only    # CPU only, about 2 minutes
python -m scilit.evaluation.final_eval                  # + retrieval with the neural models, review report, verifier
python -m scilit.evaluation.final_eval --retrain --rerun-reviews   # everything from scratch (GPU + Ollama, hours)
python -m scilit.evaluation.final_eval --rerun-reviews --multi --tables   # + multi-query search, PDF tables, stance meter
python -m scilit.evaluation.frozen check                # the frozen test files are unchanged
python -m scilit.evaluation.agreement                   # kappa, human vs ChatGPT labels
python -m scilit.evaluation.stance_eval score --source final_test   # after filling labels/stance/sheet_final_test.csv
python -m scilit.evaluation.final_eval --gold           # + the Gold analyses (GPU + Ollama, about 1 h)
python -m scilit.evaluation.final_eval --bronze-only --gold   # their CPU parts only
pytest                                                  # 34 tests, no model needed
```

## Rebuild everything

```bash
pip install -e ".[dev]"
python scripts/download_models.py        # Hugging Face models, once
python -m scilit.corpus.collect          # OpenAlex search, seeds, snowball (needs OPENALEX_API_KEY, see .env.example)
python -m scilit.corpus.normalize        # arXiv metadata check, deduplication
python -m scilit.corpus.fetch_pdfs
python -m scilit.corpus.validate         # PDF quality gate
python -m scilit.corpus.parse_pdf
python -m scilit.corpus.make_splits      # frozen dev / test split
python -m scilit.corpus.chunk
python -m scilit.retrieval.build_index --bm25
python -m scilit.retrieval.build_index --dense BAAI/bge-m3
python -m scilit.extraction.roles        # SciBERT sentence roles
python -m scilit.extraction.citfunc      # SciCite reproduction
python -m scilit.extraction.extract      # reading grid for the comparison table
python -m scilit.corpus.tables           # results tables from the PDFs (optional, ~40 min)
```

Command line review: `python -m scilit.generation.review "your question" [--bronze]`.

## Documentation

| File | Content |
| --- | --- |
| `docs/system_card.md` | the pipeline, both modes, latency, failure handling |
| `docs/data_card.md` | corpus, sources, licences, every test file and who labelled it |
| `docs/model_cards.md` | one card per component: method, data, score, limit |
| `docs/limitations.md` | quantified limitations, generated from the reports |
| `docs/annotation_guide.md` | labelling instructions and agreement |
| `docs/journal.md` | project log and kanban |
| `scilit/experiments.md` | every experiment with its config, result and command |
| `configs/frozen.json` | frozen test files: role, date, SHA-256 |
| `AI_USAGE.md` | declaration of AI assistant use |

## Project layout

```
scilit/src/scilit/
  corpus/       collection, metadata, PDF validation and parsing, chunking
  retrieval/    BM25 and dense indexes, language rules and lexicon, hybrid search and reranking
  extraction/   sentence roles (rules, TF-IDF, SciBERT), citation function, reading grid
  generation/   reader, synthesis, verifier, comparison table, LLM client
  evaluation/   Bronze, retrieval and end-to-end evaluation, verifier set, agreement, frozen files, final report
  api/          FastAPI server and web interface
configs/        themes, lexicon, scope thresholds, splits, frozen-file manifest
labels/         test, held-out and dev questions, relevance, section and verifier labels
reports/        evaluation results and the error CSV
tests/          automated tests (run on every push by GitHub Actions)
```

## Limitations

Quantified version, generated from the reports: `docs/limitations.md`.

- 1,109 papers on 13 themes: outside them SciLit gives a thin answer or refuses.
- PDF tables are dropped by the parser; `corpus/tables.py` recovers them as citable rows (used with `SCILIT_TABLES=1`), but complex tables (merged cells, rotated) are read imperfectly.
- The Bronze lexicon only knows the theme vocabulary; French questions are often refused by the scope rule (12/30).
- MiniCheck still accepts about 8 % of unsupported sentences, which is why every citation links to its PDF sentence.
- Part of the test labels were made by LLMs (declared); 52 relevance pairs were checked by a human.
- GPU inference is not bitwise reproducible: averages are stable, a single review can vary slightly.
