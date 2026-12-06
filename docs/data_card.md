# Data card — SciLit

## Corpus

| | |
| --- | --- |
| Content | 1,109 NLP research papers (full text parsed from PDF), 331,566 sentences, 68,510 passages |
| Language | English |
| Scope | 13 themes, one per chapter of the NLP module (`configs/themes.yaml`), years 2013–2025 |
| Source | OpenAlex (metadata, CC0) and arXiv (metadata check); PDFs from open-access links only |
| Licence | each paper keeps its own licence (mostly arXiv non-exclusive or CC BY). PDFs and parsed text stay on the machine (`data/` is not in Git); only identifiers and metadata are shared |
| Consent / personal data | published scientific work; the only personal data are author names already public in the papers. No partner or private data |
| Anonymisation | not needed (public authors are cited on purpose: attribution is what the system checks) |

**Funnel.** 1,549 candidates → −58 duplicates (union-find on DOI / arXiv ID) → 1,491 → −293 PDFs not downloadable →
1,198 → −24 failing the PDF gate (does not open, no text layer, garbled, not English, wrong PDF) → 1,174 parsed →
−65 without a paper structure → **1,109**. Reports: `reports/corpus/validation_summary.md`, `reports/corpus/parse_report.md`.

## Evaluation data

Every file below is frozen: date and SHA-256 in `configs/frozen.json`, checked by
`python -m scilit.evaluation.frozen check` and by the test suite.

| File | Content | Labelled by | Role | Frozen |
| --- | --- | --- | --- | --- |
| `configs/splits.json` | 70 % dev / 30 % test papers, by paper, stratified by theme | — | dev / test split | 2026-10-22 |
| `labels/queries.tsv` | 30 test questions, English + French | written by the team | test | 2026-10-24 |
| `labels/queries_multi.tsv` | the same 30 in Arabic and Tunisian (arabizi) | translated by an LLM (Claude), declared | test | 2026-11-07 |
| `labels/qrels_chatgpt.tsv` | 530 (question, paper) relevance grades 0/1/2, pooled | ChatGPT, declared | test labels | 2026-10-24 |
| `labels/qrels.tsv` | 52 of those pairs, judged again | a human | agreement check | 2026-10-24 |
| `labels/qrels_claude.tsv` | the same 530 pairs, judged blind | Claude, declared | second label set | 2026-11-07 |
| `labels/scope_test.tsv` | 30 out-of-scope questions × 4 languages (15 everyday, 15 near misses) | written by an LLM (Claude), declared | scope test | 2026-11-07 |
| `labels/heldout.tsv` | 12 questions written after the design was fixed | written by the team | clean test of the review | 2026-10-26 |
| `labels/dev_scope.tsv`, `labels/dev_scope_multi.tsv` | in-scope and out-of-scope questions, 4 languages | written by the team / an LLM | dev (scope thresholds only) | 2026-10-26 / 2026-11-07 |
| `labels/sections/headings.csv` | 150 headings (75 dev, 75 test) with their section type | Claude, declared | dev / test | 2026-10-26 |
| `labels/verify/items.jsonl`, `sheet_chatgpt.csv` | 113 (sentence, sources) pairs: 53 real + 60 traps | ChatGPT, declared; traps known by construction | verifier test | 2026-10-26 |
| `labels/robustness/paraphrases.tsv` | one paraphrase per test question (invariance tests) | written by an LLM (Claude), declared | test (Gold) | 2026-11-21 |
| `labels/inconsistency/perturbations.jsonl` | 150 abstract sentences × 3 versions (original, number changed, direction flipped) | rules, seed 0: labels by construction | test (Gold) | 2026-11-21 |
| `labels/inconsistency/sheet_human.csv` | 40 real abstract sentences flagged by the number rule | label column EMPTY, for a human | human check (Gold) | — |
| `labels/judge/sheet_teacher.csv` | 40 pool pairs outside the 52 human pairs (created by `llm_judge`) | label column EMPTY, for a human / the teacher | judge validation (Gold) | — |
| `labels/qrels_qwen.tsv`, `labels/verify/sheet_qwen.csv` | Qwen's own judgments | Qwen2.5-7B (LLM labels) | only to validate Qwen as a judge, never test labels | — |
| CSAbstruct (Cohan et al., 2019) | sentence roles, 5 classes | humans (public) | train / dev / test, deduplicated | official |
| SciCite (Cohan et al., 2019) | citation function, 3 classes | humans (public) | reproduction | official |

**Agreement.** Human vs ChatGPT on 52 pairs: kappa 0.64 on "any relevance vs none" (87 % agreement), 0.42 on the 3
levels and on the stricter "relevant vs not" cut (`reports/agreement.md`). Most disagreements are 1 vs 2.
Claude vs human on the same 52 pairs: 0.48 (3 levels), 0.63 (relevant vs not). ChatGPT grades half the pool
"relevant", Claude a quarter, the human a third: the ChatGPT labels are lenient.

**Leakage.** 172 of the 1,349 official CSAbstruct test sentences (12.7 %) also appear in train; `roles.dedupe` removes
them (and dev duplicates) before any score. SciCite: 0 test duplicates.

**Added after the Bronze review.** `data/parsed/tables.jsonl`: rows of the papers' results tables
(`python -m scilit.corpus.tables`, stays in `data/`). `labels/stance/sheet_<run>.csv`: stance labels for the stance
meter, to be filled by a human (or an LLM, declared).

**Per language.** Corpus: English only. Questions: English, French, Arabic, Tunisian arabizi (30 each). Results per
language: Table 2 of `reports/bronze_eval.md`.
