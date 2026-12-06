# SciLit — Experiment log

Every number shown in the presentation is in this file, with the command that produced it.
Test sets are frozen (hashes in `reports/bronze_eval.md`, section "Frozen test files").
Labels made by an LLM are declared as such.

---

## exp_001 — Initial setup
- **Date**: 2026-10-08
- **Component**: infrastructure
- **Result**: project structure in place

## exp_002 — Corpus and parsing
- **Date**: 2026-10-22
- **Component**: corpus (Lot A)
- **Config**: OpenAlex keyword search + 41 seed papers + citation snowball, 13 themes; arXiv metadata check; PDF quality gate; PyMuPDF rule parser
- **Result**: 1,549 candidates → 1,174 PDFs parsed (0 errors, 65 without a paper structure) → 1,109 structured papers; 331,566 sentences (282 per paper); 68,510 passages indexed
- **Command**: `corpus.collect`, `corpus.normalize`, `corpus.fetch_pdfs`, `corpus.validate`, `corpus.parse_pdf` → `reports/corpus/parse_report.md`

## exp_003 — Frozen test set for retrieval
- **Date**: 2026-10-24
- **Component**: data (Lot A)
- **Config**: 30 test questions (`labels/queries.tsv`, English + French versions); relevance labels 0/1/2 by ChatGPT on pooled results (`labels/qrels_chatgpt.tsv`, LLM labels)
- **Agreement**: 52 pairs labelled by a human (`labels/qrels.tsv`) vs ChatGPT: kappa 0.42 on 3 levels, 0.64 on relevant / not relevant (87% agreement)

## exp_004 — Retrieval methods
- **Date**: 2026-10-24
- **Component**: retrieval (Lot D)
- **Config**: 30 test questions, paper-level ranking, `evaluation.retrieval_eval`
- **Result (test)**:

| System | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- |
| BM25 (EN) | 0.652 | 0.950 | 0.823 |
| Dense BGE-M3 (EN) | 0.621 | 0.888 | 0.786 |
| Hybrid RRF (EN) | 0.654 | 0.883 | 0.818 |
| Hybrid + rerank (EN) | 0.684 | 0.928 | 0.827 |
| Hybrid + rerank (FR) | 0.486 | 0.864 | 0.634 |
| BM25, fixed-size chunks | 0.513 | 0.893 | 0.673 |

- **Significance**: hybrid + rerank vs BM25 on nDCG@10, paired bootstrap p = 0.42 (not significant)

## exp_005 — Sentence roles, official CSAbstruct split (superseded by exp_007)
- **Date**: 2026-10-24
- **Component**: claims / representations (Lots B, C)
- **Result (test)**: rules 0.344, TF-IDF 0.724, SciBERT 0.760 ± 0.005 macro-F1 (3 seeds)

## exp_006 — Reproduced published result: citation function (SciCite)
- **Date**: 2026-10-24
- **Component**: reproduction
- **Config**: SciBERT fine-tuned, 3 seeds (13, 42, 2024), model chosen on dev; `extraction.citfunc`
- **Result (test)**: TF-IDF 0.799; SciBERT **0.855 ± 0.017** macro-F1; published 0.8549 (Beltagy et al., 2019); paired bootstrap vs TF-IDF p = 0.000
- **Gap**: +0.0001, within one standard deviation across seeds

## exp_007 — Data leakage found in CSAbstruct, classifiers re-run on clean splits
- **Date**: 2026-10-25
- **Component**: data (Lot A), claims (Lots B, C)
- **Finding**: 172 of the 1,349 official test sentences (12.7%) also appear in train; TF-IDF scores 94% on them
- **Fix**: `roles.dedupe` removes from dev and test every sentence already seen (23 dev, 214 test removed); SciCite: 14 dev, 0 test removed
- **Result (clean test, 1,135 sentences)**: majority class 0.095, cue rules 0.357, TF-IDF 0.691, SciBERT **0.749 ± 0.005** (micro 0.746), bootstrap SciBERT vs TF-IDF p ≤ 0.001; dev 0.59–0.61 (dev labels have lower annotator confidence: 0.63 vs 0.83 on test)
- **Citation function (clean)**: 0.855 ± 0.017, unchanged

## exp_008 — Review, first design (single LLM call + repair)
- **Date**: 2026-10-25
- **Component**: generation (beyond Bronze)
- **Result (30 test questions)**: claims supported 81.6%; synthesis sentences supported 59.6% before repair, 61.7% after; repairs accepted 4 of 74
- **Diagnosis**: wrong claim cited, contrasts not stated by any source, filler forced by the output schema

## exp_009 — Review, plan-then-write vs single call, same reading cards
- **Date**: 2026-10-26
- **Component**: generation (beyond Bronze)
- **Config**: `review_eval run` once per question set, then `replay` on the saved cards; held-out set = 12 questions written after the design was fixed (`labels/heldout.tsv`)
- **Result**:

| Set | Plan-then-write supported | Single call supported | p | Kept / review (plan vs single) | p |
| --- | --- | --- | --- | --- | --- |
| Test (30) | 0.952 | 0.529 | < 0.0001 | 4.93 vs 3.23 | < 0.0001 |
| Held-out (12) | 0.929 | 0.675 | 0.0002 | 4.25 vs 3.75 | 0.16 |

- **Run-to-run noise** (same cards, replayed): 0.949 vs 0.948 supported
- **Note**: test questions were inspected during design; the held-out result is the clean one

## exp_010 — Planner: assign every claim
- **Date**: 2026-10-26
- **Component**: generation (beyond Bronze)
- **Finding**: the previous planner used 88% of the claims of the first paper listed and 38% of the last ones, for papers equally relevant
- **Result (test / held-out)**: claims used 0.833 / 0.807 (was 0.628 / 0.652); top-4 vs last-4 papers 0.860 vs 0.805 (was 0.731 vs 0.523); supported 0.936 / 0.908 (was 0.952 / 0.929, p = 0.26 / 0.30, not significant)

## exp_011 — Verifier comparison
- **Date**: 2026-10-26
- **Component**: verification (beyond Bronze)
- **Config**: 113 (sentence, sources) items: 53 real pairs from the runs + 60 hard cases (numbers changed or swapped, entity swapped, finding reversed, unsupported clause, qualifier removed, same topic but unstated); labels by ChatGPT (LLM labels); threshold chosen on the calibration half, results on the test half (56 items)
- **Result (test half)**:

| Verifier | False acceptance | False rejection | Balanced accuracy | Precision (supported) |
| --- | --- | --- | --- | --- |
| DeBERTa-v3 NLI, threshold 0.5 | 0.333 | 0.438 | 0.615 | 0.692 |
| DeBERTa-v3 NLI, calibrated 0.2 | 0.375 | 0.375 | 0.625 | 0.690 |
| Bespoke-MiniCheck-7B | **0.083** | **0.156** | **0.880** | **0.931** |

- **Known issue**: 20 hard cases (unsupported clause, qualifier removed) were badly generated and do not test their type
- **Decision**: MiniCheck becomes the default verifier

## exp_012 — Review with MiniCheck
- **Date**: 2026-10-26
- **Component**: generation + verification (beyond Bronze)
- **Result (test / held-out)**: claims accepted 0.874 / 0.846; synthesis sentences accepted 0.915 / 0.924; kept per review 5.73 / 5.08; claims used 0.824 / 0.844; synthesis time 61 s / 48 s per question

## exp_013 — Bronze evaluation (classical components only)
- **Date**: 2026-10-26
- **Component**: all Bronze components (Lots A–D)
- **Command**: `python -m scilit.evaluation.bronze_eval run` → `reports/bronze_eval.md`, `reports/bronze_errors.csv`
- **Labels**: section headings labelled by an LLM (Claude), declared; other test sets as in exp_003 and exp_007
- **Result (test)**:

| Component | Lot | Bronze method | Trivial baseline | Metric | Baseline | Bronze | N test |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Retrieval | D | BM25 | random ranking | Recall@10 | 0.009 | 0.652 | 30 queries |
| Retrieval | D | BM25 | random ranking | MRR | 0.030 | 0.950 | 30 queries |
| Sections | B | heading lexicon + inheritance | majority (appendix) | macro-F1 | 0.025 | 0.779 | 75 headings |
| Claims (sentence roles) | B | cue patterns | majority (method) | macro-F1 | 0.095 | 0.357 | 1,135 sentences |
| Claims (sentence roles) | C | TF-IDF 1-2 grams + logistic regression | majority (method) | macro-F1 | 0.095 | 0.691 | 1,135 sentences |
| Review by template | D | BM25 + quoted sentences | — | references that exist | — | 1.000 | 240 references |
| Out-of-scope rule | E | IDF-weighted coverage ≥ 0.557 | always answer | balanced accuracy | 0.500 | 0.900 | 30 in + 5 out |

- **Dev vs test (rules)**: sections 0.789 / 0.779; cue patterns 0.278 / 0.357
- **Per language (BM25)**: Recall@10 EN 0.652, FR 0.047; MRR EN 0.950, FR 0.095
- **Pipeline**: 7.93 quoted sentences per review, 58.3% of the papers read judged relevant, latency 0.42 s (max 0.99 s), 30/30 in-scope questions answered, 4/5 out-of-scope questions abstained
- **Errors**: 152 retrieval, 579 cue patterns, 41 sections, categorised in `reports/bronze_errors.csv`

## exp_014 — Out-of-scope threshold (Bronze)
- **Date**: 2026-10-26
- **Component**: integration (Lot E)
- **Config**: `bronze_eval tune-scope` on `labels/dev_scope.tsv` (12 in-scope + 12 out-of-scope questions, written for this purpose, never the test set); best balanced accuracy, middle of the widest gap
- **Result (dev)**: threshold 0.557, balanced accuracy 0.917 (12/12 in-scope answered, 10/12 out-of-scope abstained; missed: "What is the capital of Australia?", "Symptoms of the common cold in children")

## exp_015 — Bronze multilingual search (lexicon translation + BM25)
- **Date**: 2026-11-07
- **Component**: retrieval (Lot D), integration (Lot E)
- **Why**: the guide asks for results per language and a Tunisian demo input; Bronze BM25 found almost nothing for French (Recall@10 0.047)
- **Config**: language by rules (`retrieval/lexicon.py`); bilingual lexicon `configs/lexicon_nlp.tsv` FR / AR / Tunisian → EN, built only from the vocabulary of `configs/themes.yaml` (a test enforces it), never from test questions; Arabic light stemming; then BM25 as before. New test file `labels/queries_multi.tsv`: the 30 test questions in Arabic and Tunisian arabizi, translated by an LLM (Claude, declared), frozen 2026-11-07
- **Result (test, Recall@10, BM25 alone → lexicon + BM25)**: FR 0.047 → 0.483; AR 0.057 → 0.352; TN 0.187 → 0.469; EN unchanged 0.652. Language identification 115/120 (EN 30, FR 30, AR 30, TN 25 of 30)
- **Declared**: the Tunisian function-word list was extended after a first look at the Tunisian test questions, so the TN language-identification score is optimistic. An Arabic stemming bug (bi- / li- stripped from short words such as لغوي) was found by a unit test after the first test run and fixed; Arabic Recall@10 went from 0.366 to 0.352 (the reported number)
- **Command**: `python -m scilit.evaluation.bronze_eval run` → Table 2 of `reports/bronze_eval.md`

## exp_016 — Out-of-scope thresholds per language (Bronze)
- **Date**: 2026-11-07
- **Component**: integration (Lot E)
- **Why**: a translated question keeps fewer words, so its coverage is lower; one shared threshold refused most non-English questions (dev balanced accuracy 0.665)
- **Config**: `bronze_eval tune-scope` on 68 dev questions (`labels/dev_scope.tsv` + `labels/dev_scope_multi.tsv`, the latter written by an LLM, declared); one threshold per detected language, best balanced accuracy, middle of the widest gap → `configs/bronze.json`
- **Result (dev)**: EN 0.557 (0.829), FR 0.482 (0.682), AR 0.003 (0.958), TN 0.284 (0.909)
- **Result (test)**: English 30/30 answered, out-of-scope 4/5 refused (balanced accuracy 0.900, unchanged); in-scope answered FR 12/30, AR 30/30, TN 20/30. French is the weak case: the dev set has only 4 French out-of-scope questions, and untranslated French words lower the coverage

## exp_017 — Agreement script and error table
- **Date**: 2026-11-07
- **Component**: data (Lot A), integration (Lot E)
- **Config**: `python -m scilit.evaluation.agreement` (human vs ChatGPT on the 52 doubly judged pairs); `bronze_eval run` groups errors into 4–6 categories per component with an example and a correction idea
- **Result**: kappa 0.64 on any relevance vs none (87 % agreement), 0.42 on 3 levels and on the stricter relevant-vs-not cut (71 % agreement). 761 categorised errors: 579 role patterns, 136 retrieval, 41 sections, 5 language identification

## exp_018 — Frozen-file manifest, tests, one-command evaluation
- **Date**: 2026-11-07
- **Component**: reproducibility
- **Config**: `configs/frozen.json` (14 files, role, freeze date, SHA-256 with line endings normalised) checked by `python -m scilit.evaluation.frozen check` and by the test suite; 22 automated tests (`pytest`, no model needed) run on GitHub Actions; `python -m scilit.evaluation.final_eval` runs every evaluation and writes `reports/final_results.md`

## exp_019 — Multi-query search
- **Date**: 2026-11-07
- **Component**: retrieval (beyond Bronze)
- **Config**: `retrieval/expand.py`: Qwen writes 3 sub-queries, each searched with hybrid + rerank, RRF over paper ranks; sub-queries cached
- **Command**: `python -m scilit.evaluation.retrieval_eval --multi` (or `final_eval --multi`) → `reports/retrieval_eval.md`, paired bootstrap multi vs hybrid_rerank
- **Result (test, Recall@10, hybrid + rerank → multi-query)**: EN 0.684 → 0.651; FR 0.486 → 0.592; AR 0.415 → 0.521; TN 0.457 → 0.560. nDCG@10: EN 0.827 → 0.786, FR 0.634 → 0.737, AR 0.522 → 0.609, TN 0.570 → 0.667
- **Significance**: English, multi vs hybrid + rerank: p = 0.92 (Recall@10), 0.995 (nDCG@10): no gain in English
- **Caveat**: papers found only by the sub-queries were not in the ChatGPT pool, so they count as not relevant; in the condensed table (unjudged papers removed) multi-query is ahead in all four languages (EN 0.708, FR 0.686, AR 0.666, TN 0.698)
- **Decision**: useful for non-English questions (the sub-queries are written in English, which repairs the translation), not for English ones. Kept as an option (`SCILIT_SEARCH=multi`), not the default

## exp_020 — PDF tables as evidence (not measured)
- **Date**: 2026-11-07
- **Component**: corpus (Lot A), reading (beyond Bronze)
- **Config**: `corpus/tables.py` (find_tables + words in the table area, rows `t<N>r<i>`); reader adds up to 4 rows sharing words with the question when `SCILIT_TABLES=1`
- **Check on 28 papers** (development, not test): 22 with at least one table, 112 tables, 1,239 rows, about 2 s per paper; numbers read whole ("71.3 | 83 | 76.7")
- **Command**: `python -m scilit.corpus.tables`, then `SCILIT_TABLES=1 python -m scilit.evaluation.review_eval run --tag final_test_tables --set test` and `review_eval compare --tags final_test_tables final_test`
- **Result**: not measured on the test questions: the review runs with and without tables need about 3 h of GPU time and were not run before the final presentation. The extraction works (counts above); whether table rows make reviews better is open. Off by default

## exp_021 — Stance meter (not scored)
- **Date**: 2026-11-07
- **Component**: synthesis (beyond Bronze)
- **Config**: `generation/stance.py`: yes/no detection + per-paper stance from verified claims, evidence claim IDs required
- **Command**: `python -m scilit.evaluation.stance_eval predict --source final_test`, fill `labels/stance/sheet_final_test.csv`, then `stance_eval score --source final_test --labeller human`
- **Result**: not scored: no stance labels were made, so there is no accuracy to report. Shown in the interface as a prototype only

## exp_022 — Second LLM annotator for relevance (Claude)
- **Date**: 2026-11-07
- **Component**: data (Lot A), evaluation
- **Why**: the test labels come from one LLM (ChatGPT), checked on only 52 pairs by a human (kappa 0.42 on the relevant-vs-not cut)
- **Config**: Claude judged the same 530 pool pairs blind (question, title, abstract; no system name, no other labels shown), same guide → `labels/qrels_claude.tsv` (LLM labels, declared), frozen. `python -m scilit.evaluation.agreement`; `retrieval_eval --labels claude` → `reports/retrieval_eval_claude.md`
- **Result (agreement, 52 human pairs)**: Claude vs human kappa 0.48 (3 levels), 0.63 (relevant vs not, 85 % agreement); ChatGPT vs human 0.42 and 0.42 (71 %). Claude vs ChatGPT on 530 pairs: 0.26 / 0.39
- **Finding**: ChatGPT grades 50 % of the pool "relevant", Claude 23 %, the human 35 % of its pairs: the ChatGPT labels are lenient, and the human sits between the two LLMs. BM25 Recall@10 against Claude's labels: 0.715 (vs 0.652 with ChatGPT's), because there are fewer relevant papers per question
- **Declared**: Claude also helped write the code of this project, so it is not an independent annotator of the system; it labelled the pool without seeing which system found each paper

## exp_023 — Larger out-of-scope test set
- **Date**: 2026-11-07
- **Component**: integration (Lot E)
- **Why**: "4/5 out-of-scope questions refused" (exp_016) rests on 5 questions, all everyday ones
- **Config**: `labels/scope_test.tsv`, 30 questions in 4 languages (120): 15 everyday questions and 15 near misses from other sciences that share vocabulary with the corpus (medical image segmentation, protein structure, LiDAR detection…). Written by an LLM (Claude, declared) and frozen before any scoring. Thresholds unchanged (dev only)
- **Result (test, refused / 30; balanced accuracy with the 30 in-scope questions)**: EN 19/30 (0.817), FR 30/30 (0.700), AR 25/30 (0.917), TN 23/30 (0.717). Everyday questions: 14–15/15 refused in every language. Near misses: EN only 5/15 refused
- **Finding**: the coverage rule recognises off-topic vocabulary, not off-topic questions: "Convolutional neural networks for medical image segmentation" shares "neural networks" with NLP papers and is answered. The earlier 0.90 was optimistic; 0.817 is the honest English number. A fix (a topic classifier, or requiring a theme keyword) would need new dev data
- **Command**: `python -m scilit.evaluation.bronze_eval run` → Table 2 of `reports/bronze_eval.md`

---

# Gold

## exp_024 — Citation audit and the research question
- **Date**: 2026-11-21
- **Question**: does sentence-by-sentence verification remove invented citations, and at what cost in coverage?
- **Config**: `evaluation/citation_audit.py` on the saved final runs (no generation): every drafted citation followed sentence → claim ID → reading-card claim → source sentences (checked word for word in the parsed PDF) → paper in the corpus; verifier status of the run; content-word overlap for decorative citations and misattribution candidates; residual error estimated from the verifier's measured false acceptance / rejection
- **Command**: `python -m scilit.evaluation.citation_audit [--minicheck]` → `reports/citation_audit.md`
- **Result (test, 30 questions)**: 0 invented claim IDs, 0 papers outside the retrieved set or the corpus, 0 quotes missing from the PDFs, in 515 (plan) and 376 (single call) drafted citations. Unsupported before verification: plan 9.6 %, single call 57.3 % (held-out 3.2 % / 51.3 %). Claims lost by verification: plan 10.3 %, single call 42.3 %; papers lost 7.4 % / 36.8 %; words lost 9.3 % / 61.0 %. Kept-claim coverage plan vs single: +0.524 (test), +0.503 (held-out), paired bootstrap p < 0.001. 17 lexical misattribution candidates, all in single-call drafts, none kept
- **Answer**: invented references are already impossible by construction (IDs constrained by the schema and fixed in code); what verification removes is real references cited for what they do not say. Its coverage cost depends on the writer: 10 % of the claims for plan-then-write, 42 % for the single call. The single call's kept review still contains an estimated 11 % (test) / 8 % (held-out) unsupported sentences given MiniCheck's measured error rates; for plan-then-write the estimate is not identifiable (the run rejects fewer sentences than the verifier's false rejection rate)

## exp_025 — Coverage bias
- **Date**: 2026-11-21
- **Config**: `evaluation/coverage_bias.py`: corpus → relevant (ChatGPT labels) → retrieved → verified → cited, by source (seed / keyword / snowball), venue, year, OpenAlex popularity quartile; chi-square per stage, Mann-Whitney, recall by quartile
- **Command**: `python -m scilit.evaluation.coverage_bias` → `reports/coverage_bias.md`
- **Result (42 questions)**: retrieved papers differ from the corpus (source p < 0.001, venue p = 0.040, year p = 0.017, popularity p = 0.062) but not from the relevant papers (p = 0.11–0.65); cited papers do not differ from retrieved ones on any dimension (p = 0.17–0.98). Median citations: corpus 40, relevant 46, retrieved 61, cited 60. Recall in the 8 retrieved: 0.424 (least cited quartile) vs 0.566 (most cited), chi-square p = 0.10
- **Finding**: the synthesis does not reproduce a popularity bias of its own; retrieval leans towards cited papers (not significant on 30 questions)

## exp_026 — Abstract vs results inconsistency
- **Date**: 2026-11-21
- **Config**: `evaluation/inconsistency.py`: rule detector (claim numbers of the abstract must appear in the results sections or captions, rounding and percent tolerated) and MiniCheck detector (abstract sentence vs its 5 closest results sentences); 150 consistent abstract sentences × 3 versions (original, number changed, direction flipped), seed 0, frozen (`labels/inconsistency/perturbations.jsonl`)
- **Command**: `python -m scilit.evaluation.inconsistency [--minicheck]` → `reports/inconsistency.md`
- **Result (rule)**: corpus scan, 853 of 1,375 abstract numbers found (62 %), 328 sentences flagged in 184 papers. Perturbations: false alarm 0/150, number changed 148/150, direction flipped 0/150 (balanced accuracy 0.747; the first two are true by construction). MiniCheck (5 closest results sentences): false alarm 106/150 (71 %), number changed 150/150, direction flipped 145/150 (97 %), balanced accuracy 0.638: it catches the flipped directions the rule cannot see, but flags most correct sentences too. Follow-up: exp_032
- **Human check**: `labels/inconsistency/sheet_human.csv`, 40 flagged real sentences, label column empty

## exp_027 — Retrieval invariance (INV)
- **Date**: 2026-11-21
- **Config**: `evaluation/robustness.py`: one paraphrase per test question (written by Claude, declared, frozen `labels/robustness/paraphrases.tsv`), 1 and 3 rule-based typos (seed 0), lower case without punctuation; overlap@10 with the original top 10, Δ Recall@10 / nDCG@10, paired bootstrap
- **Command**: `python -m scilit.evaluation.robustness` → `reports/robustness.md`
- **Result (BM25)**: paraphrase overlap@10 0.53, Δ nDCG@10 −0.201; 1 typo 0.67, −0.138; 3 typos 0.45, −0.318 (all p < 0.001); case 1.00, 0
- **Result (neural)**: overlap@10 under paraphrase / 1 typo / 3 typos / lower case: dense 0.66 / 0.82 / 0.56 / 0.89, hybrid 0.61 / 0.72 / 0.49 / 0.93, hybrid + rerank 0.65 / 0.79 / 0.59 / 0.90; Δ nDCG@10 for hybrid + rerank −0.109 / −0.039 / −0.127 / −0.023 (BM25 −0.201 / −0.138 / −0.318 / 0)
- **Finding**: the dense encoder and the reranker roughly halve the loss caused by typos and rewording; BM25 is the only method fully invariant to case
- **Caveat**: labels pooled from the original wording, so Δ are upper bounds on the loss

## exp_028 — Qwen as a judge, validated against human labels
- **Date**: 2026-11-21
- **Config**: `evaluation/llm_judge.py`: Qwen2.5-7B grades the 530 pool pairs (same instructions as ChatGPT and Claude) and labels the 113 verifier items (same prompt as ChatGPT); kappa with bootstrap 95 % CI vs the 52 human pairs, ChatGPT and Claude. Decision rule fixed before the run: usable as an annotator only if its kappa with the human (any vs none) is at least ChatGPT's (0.64)
- **Command**: `python -m scilit.evaluation.llm_judge` → `reports/llm_judge.md`
- **Result (52 human pairs)**: kappa with the human, 3 levels / any vs none: Qwen 0.39 / 0.39 [0.10, 0.65], ChatGPT 0.42 / 0.64 [0.37, 0.86], Claude 0.48 / 0.58 [0.34, 0.80]. On the 530 pool pairs, Qwen vs ChatGPT 0.32, Qwen vs Claude 0.35. Support (113 verifier items, vs ChatGPT): kappa 0.36 on 4 labels, 0.56 [0.42, 0.70] supported vs not
- **Decision (rule fixed before the run)**: 0.39 < 0.64, so Qwen is NOT used as an annotator; the external labels stay. Teacher / human sheet `labels/judge/sheet_teacher.csv` (40 pairs outside the 52, half where Qwen and ChatGPT disagree), label column empty

## exp_029 — Sentence roles: error analysis and a neural baseline
- **Date**: 2026-11-21
- **Config**: `evaluation/roles_errors.py`: every test error categorised by reproducible rules (no cue, competing cues, misleading cue, cue ignored, 'other' boundary, other cue), by position and length; 40 errors in `reports/roles_errors.csv` for a human check. `extraction/roles.py --bert-base`: bert-base-uncased with SciBERT's recipe and seeds
- **Command**: `python -m scilit.evaluation.roles_errors`, `python -m scilit.extraction.roles --bert-base`
- **Result (SciBERT, saved model)**: 288 errors of 1,135 sentences: no cue 156 (54 %), misleading cue 50, cue ignored 30, other cue 23, competing cues 18, 'other' boundary 11
- **Result (bert-base)**: 0.728 ± 0.011 macro-F1 vs SciBERT 0.749 ± 0.005 (3 seeds); paired bootstrap p = 0.092: scientific pretraining gives about 2 points, not significant on 1,135 sentences
- **Finding**: most errors are sentences whose role no word reveals; they need the neighbouring sentences. Follow-up: exp_031

## exp_030 — Transfer and abstention by language; quantified limitations
- **Date**: 2026-11-21
- **Config**: `evaluation/language_eval.py` (retrieval transfer and Bronze scope rule per language from the reports; `--abstention`: full pipeline on 5 everyday + 5 near-miss out-of-scope questions per language); `evaluation/limitations.py` writes `docs/limitations.md` from the reports
- **Result**: share of the English Recall@10 kept, hybrid + rerank: FR 71 %, AR 61 %, TN 67 %; multi-query: FR 91 %, AR 80 %, TN 86 % (multi-query vs hybrid + rerank in FR / AR / TN: p < 0.001). Full-pipeline abstention: optional (`final_eval --gold-full`), not run
- **One command for all of Gold**: `python -m scilit.evaluation.final_eval --gold` (section 7 of `reports/final_results.md`)

## exp_031 — Sentence roles with context (improvement from exp_029)
- **Date**: 2026-11-22
- **Hypothesis**: 54 % of SciBERT's errors have no role cue in the sentence; giving the model the sentence's position and its neighbours should fix part of them (the published 83.1 micro-F1 reads the whole abstract)
- **Config**: `extraction/roles.py --context`: same SciBERT, recipe, seeds and deduplicated splits; input = (sentence, "position i of n. before: … after: …"), 256 tokens; saved to `models/roles_scibert_ctx`; paired bootstrap vs the saved sentence-alone model; error analysis `roles_errors --system scibert_ctx`
- **Commands**: `python -m scilit.extraction.roles --context`, `python -m scilit.evaluation.roles_errors --system scibert_ctx`
- **Result**: macro-F1 0.794 ± 0.007 vs 0.749 ± 0.005 for the sentence alone (+4.6 points); micro-F1 0.808 vs 0.746 (published 83.1 with the whole abstract); paired bootstrap p = 0.001. Errors 288 → 220; 'no cue' errors 156 → 107; error rate in the first third of the abstract 20 % → 13 %. Per label: background 0.88, objective 0.62, method 0.78, result 0.80, other 0.90
- **Finding**: the error analysis predicted the fix; reading the neighbours removes a third of the errors that no word could explain
- **Scope**: the pipeline keeps the sentence-alone model, so the frozen review runs stay valid

## exp_032 — Abstract checker: better evidence and claim clauses (improvement from exp_026)
- **Date**: 2026-11-22
- **Problem**: MiniCheck with the 5 closest results sentences flags 71 % of CORRECT abstract sentences
- **Two changes, measured separately on the same frozen 450 items**: anchored evidence (results sentences containing the sentence's own claim numbers first); claim clauses (only the clauses carrying a number or a comparison word are checked, each alone)
- **Command**: `python -m scilit.evaluation.inconsistency --minicheck` (the first variant is reused from the saved report, not run again)
- **Result**: false alarms 106/150 → 97/150 (71 % → 65 %) with anchored evidence, direction flips still caught 144/150; balanced accuracy 0.638 → 0.667. Claim clauses add nothing on top (97/150, 143/150, 0.665)
- **Finding**: better evidence helps a little; most false alarms remain because an abstract sentence summarises what no single results sentence states. The checker is a screening tool that needs a human, not a verdict
