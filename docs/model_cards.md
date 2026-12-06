# Model cards — SciLit

One card per component that makes a decision. Bronze components first. Every score: frozen test set, with its
baseline; source report in brackets.

## Bronze (classical)

### Language identification — `retrieval/lexicon.py`
- **Method:** rules. Arabic script → AR; two Tunisian signals (function words like *kifech*, *mta3*, or digits used as
  letters inside a word: *3*, *7*, *9*) → TN; accents or French function words → FR; else EN.
- **Score:** 115/120 test questions (EN 30/30, FR 30/30, AR 30/30, TN 25/30) vs 30/120 for the majority class
  [`bronze_eval.md`].
- **Limit:** code-switched Tunisian with few Tunisian words is read as French or English. The Tunisian word list was
  extended after a first look at the Tunisian test questions, so the TN score is optimistic (declared in experiments.md).

### Lexicon translation + BM25 — `retrieval/lexicon.py`, `retrieval/search.py`
- **Method:** bilingual lexicon (`configs/lexicon_nlp.tsv`) built only from the theme vocabulary of
  `configs/themes.yaml` (a test checks it); longest match first; Arabic light stemming; names and acronyms kept.
  Then BM25Okapi (k1 1.5, b 0.75) over 68,510 passages, one result per paper.
- **Score (Recall@10, 30 questions):** EN 0.652 (random 0.009); FR 0.047 → 0.483; AR 0.057 → 0.352;
  TN 0.187 → 0.469 [`bronze_eval.md`].
- **Limit:** only theme vocabulary is translated; questions on other topics keep untranslated words.

### Section types — `corpus/parse_pdf.py: section_type`
- **Method:** heading detection from font size, bold and numbering; a lexicon maps the heading to a type; sub-sections
  inherit their parent's type.
- **Score:** macro-F1 0.779 on 75 test headings (dev 0.789) vs 0.025 majority [`bronze_eval.md`]. Labels by an LLM.
- **Limit:** paper-specific headings ("Reasoning Scorer: ROSCOE") get "other".

### Sentence roles, rules and TF-IDF — `extraction/roles.py`
- **Method:** cue regular expressions (first match wins); TF-IDF word 1–2 grams + logistic regression (C 4, balanced).
- **Data:** CSAbstruct, deduplicated (1,135 test sentences).
- **Score:** macro-F1 rules 0.357, TF-IDF 0.691 vs 0.095 majority [`roles_results.json`].
- **Limit:** 407 of 579 rule errors are sentences with no cue word.

### Scope rule — `generation/review.py`, `evaluation/bronze_eval.py tune-scope`
- **Method:** IDF-weighted share of the question's words found in its best passage; one threshold per language,
  chosen on 68 dev questions (`configs/bronze.json`).
- **Score:** English test: 30/30 in-scope answered, 4/5 out-of-scope refused (balanced accuracy 0.90 vs 0.50).
- **Limit:** translated questions keep fewer words, so in-scope French questions are refused more often (Table 2).

### Template review and quote verifier — `generation/review.py`, `generation/verify.py`
- **Method:** "Surname et al. (year) report that …" + the sentence quoted word for word; a sentence is kept only if it
  appears verbatim in its source.
- **Score:** 100 % of references exist and quote their source exactly [`bronze_eval.md`].
- **Limit:** no synthesis: it lists, it does not combine.

## Additions (beyond Bronze)

### SciBERT sentence roles — `extraction/roles.py`
- **Model:** `allenai/scibert_scivocab_uncased` (110M) + 5-class head, fine-tuned by us. AdamW lr 2e-5, weight decay
  0.01, batch 32, max 96 tokens, 3 epochs, best epoch and best seed chosen on dev; seeds 13, 42, 2024.
- **Score:** macro-F1 0.749 ± 0.005 vs TF-IDF 0.691 (p ≤ 0.001, paired bootstrap) [`roles_results.json`].
- **Use:** fills the comparison table in full mode.

### SciBERT citation function (reproduction) — `extraction/citfunc.py`
- **Same recipe on SciCite (3 classes).** Macro-F1 0.855 ± 0.017 vs published 0.8549 (Beltagy et al., 2019);
  TF-IDF 0.799 [`citfunc_results.json`]. Not used inside the pipeline.

### BGE-M3 + RRF + bge-reranker-v2-m3 — `retrieval/search.py`
- **Models:** BAAI/bge-m3 bi-encoder (568M, multilingual), FAISS exact inner product; fusion
  Σ 1/(60 + rank); cross-encoder BAAI/bge-reranker-v2-m3 on the top 50. Used as released, no training.
- **Score:** English Recall@10 0.684 (BM25 0.652; nDCG@10 p = 0.42, not significant); French 0.486
  [`retrieval_eval.md`]. Arabic and Tunisian: run `retrieval_eval` (added in this version).

### Qwen2.5-7B-Instruct — `generation/llm.py`, `reader.py`, `review.py`
- **Model:** 4-bit Q4_K_M via Ollama, temperature 0, context 8,192, JSON-schema constrained decoding. Prompted only.
- **Use:** one reading card per paper (relevance + up to 4 claims with sentence IDs); plan (every claim assigned);
  one sentence per point, the writer sees only its claims.
- **Score:** claims supported 0.874 (test) / 0.846 (held-out); sentences supported 0.915 / 0.924 with MiniCheck;
  plan-then-write vs single call 0.952 vs 0.529 (p < 0.0001) [`review_eval.md`].
- **Limit:** reads at most 30 sentences per paper; 2–3 min per review on a laptop GPU.

### Bespoke-MiniCheck-7B — `generation/verify.py`
- **Model:** fact checker (Yes/No: is the sentence supported by the document?) via Ollama. Used as released.
- **Score (56 test items, ChatGPT labels):** false acceptance 0.083 vs DeBERTa 0.333; balanced accuracy 0.880 vs
  0.615; precision 0.931 [`verifier_eval_chatgpt.md`].
- **Limit:** 20 of the 60 trap items were badly generated (documented).

### DeBERTa-v3 NLI — kept for comparison only (`--verifier deberta`).

## Additions after the Bronze review (measured by `final_eval --rerun-reviews --multi --tables`)

### Multi-query search — `retrieval/expand.py`
- **Method:** Qwen2.5-7B writes 3 English sub-queries (core topic, method, evaluation); the question and each
  sub-query are searched with hybrid + rerank; paper rankings fused with RRF. Sub-queries cached
  (`data/cache/subqueries.json`) so every run uses the same searches.
- **Measured:** Recall@10, MRR, nDCG@10 vs hybrid + rerank on the 30 test questions in 4 languages, paired bootstrap.
- **Limit:** papers found only by sub-queries may be unjudged in the pool (counted as not relevant): see the
  condensed table of `reports/retrieval_eval.md`. One extra LLM call per question.

### PDF tables — `corpus/tables.py`
- **Method:** pages with a "Table N" caption; PyMuPDF `find_tables` for the area; words inside the area grouped into
  lines and cells (numbers stay whole); one citable row per line, `t<N>r<i>`, with the header as context.
- **Use:** with `SCILIT_TABLES=1` the reader adds the 4 rows sharing the most words with the question; the verifier
  checks claims against them like sentences.
- **Measured:** extraction counts; review with vs without table rows on the test questions (supported share,
  claims citing a table row), paired bootstrap.
- **Limit:** merged or rotated cells and multi-line cells are read imperfectly.

### Stance meter — `generation/stance.py`
- **Method:** Qwen decides whether the question is yes/no and restates it as a statement; for each paper with
  verified claims, it answers supports / contradicts / mixed / no answer and must point to the claim IDs it relies
  on (no evidence → "no answer").
- **Measured:** per-paper stance vs labels (`labels/stance/sheet_<run>.csv`), accuracy and macro-F1 vs the
  majority class (`stance_eval score`). Labels to be made by a human, or by an LLM declared as such.
- **Limit:** only as good as the verified claims; few test questions are yes/no.

## Gold analyses (`final_eval --gold`; numbers in `reports/final_results.md`, section 7)

### Citation audit — `evaluation/citation_audit.py`
- **Method:** every drafted citation followed to its claim, source sentences (word for word in the parsed PDF) and paper;
  decorative citations and misattribution candidates by content-word overlap (lexical: candidates, not verdicts; checked by
  MiniCheck with `--minicheck`); residual unsupported share from the verifier's measured error rates.
- **Score (test):** 0 invented references; unsupported before verification 9.6 % (plan) vs 57.3 % (single call); claims lost
  10.3 % vs 42.3 % [`citation_audit.md`].
- **Limit:** the residual estimate rests on 56 verifier test items labelled by ChatGPT.

### Abstract vs results detector — `evaluation/inconsistency.py`
- **Method:** rule (claim numbers of the abstract found in the results sections / captions, rounding and percent tolerated)
  and MiniCheck (abstract sentence vs its 5 closest results sentences).
- **Score:** constructed perturbations, 150 × 3 [`inconsistency.md`]; the rule cannot see flipped directions.
- **Limit:** tables are not in the parsed text, so a real-paper flag usually means "not found", not "false" (human sheet).

### Qwen2.5-7B as a judge — `evaluation/llm_judge.py`
- **Method:** same instructions as the ChatGPT and Claude annotators; JSON schema, temperature 0; cached answers.
- **Validation:** kappa with bootstrap 95 % CI vs the 52 human pairs; rule fixed before the run (usable only if its kappa
  on "any vs none" ≥ ChatGPT's) [`llm_judge.md`].

### bert-base-uncased sentence roles (neural baseline) — `extraction/roles.py --bert-base`
- **Method:** SciBERT's exact recipe (lr 2e-5, batch 32, 3 epochs, epoch and seed chosen on dev, seeds 13 / 42 / 2024) with a
  general-domain encoder of the same size: isolates the effect of scientific pretraining.
- **Score:** `bert_base_*` keys of `roles_results.json`, paired bootstrap vs SciBERT.

### SciBERT sentence roles with context (improvement) — `extraction/roles.py --context`
- **Method:** the same SciBERT and recipe; each sentence is read as a pair with its position in the abstract and its
  previous and next sentences (256 tokens). Motivated by the error analysis: most errors had no role cue in the sentence.
- **Score:** `scibert_ctx_*` keys of `roles_results.json`, paired bootstrap vs the sentence-alone model; errors in
  `roles_errors_ctx.md`.
- **Limit:** saved as `models/roles_scibert_ctx`; the pipeline still uses the sentence-alone model, so the frozen
  review runs stay comparable.
