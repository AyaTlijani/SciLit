# Limitations (quantified)

Written by `python -m scilit.evaluation.limitations` from the report files: every number below comes from the report named next to it. 'not run' = that step has not been run yet on this machine.

## 1. Coverage of the corpus
- 1,109 structured papers on 13 themes: a question outside them gets a thin answer or a refusal (full-pipeline abstention on out-of-scope questions: not run, `reports/language_eval.md`).
- The default parser drops tables (`corpus/tables.py` is optional): only 62 % of the 1375 claim numbers of the abstracts are found in the parsed results sections (`reports/inconsistency.md`); a claim reported only in a table cannot be verified.
- Verification costs coverage: in the final system 10 % of the claims cited by the draft and 7 % of the papers disappear from the review (single call: 42 % and 37 %; `reports/citation_audit.md`).

## 2. Factuality
- No invented reference in 515 drafted citations (constrained decoding, IDs fixed in code), but real references can still be cited for what they do not say: 57 % of the single-call sentences and 10 % of the plan-then-write ones before verification.
- The verifier (MiniCheck) wrongly accepts 8 % of unsupported sentences on 56 test items (ChatGPT labels, wide interval); estimated share of unsupported sentences left in a single-call review after verification: 11 %.
- A flipped direction ('improves' -> 'degrades') is invisible to the number rules: detected 0 % by the rule, 97 % by MiniCheck, which also flags 71 % of the correct sentences (65 % with anchored evidence and claim clauses, which detect 95 % of the flips) (constructed perturbations, `reports/inconsistency.md`).

## 3. Bias
- Retrieval moves towards cited papers: median OpenAlex citations 40 in the corpus, 46 among relevant papers, 61 among retrieved ones (`reports/coverage_bias.md`).
- Recall in the 8 retrieved papers: 0.424 for the least cited quartile vs 0.566 for the most cited (chi-square p = 0.1041). The synthesis adds no measurable bias of its own (cited vs retrieved, popularity: p = 0.9025).
- The corpus itself is English, open access and PDF-available only (`docs/data_card.md`).

## 4. Languages
- The corpus is English; non-English questions keep part of the English Recall@10 (hybrid + rerank: FR 71 %, AR 61 %, TN 67 %; multi-query: FR 91 %, AR 80 %, TN 86 %).
- The Bronze scope rule answers only 12/30 French and 20/30 Tunisian in-scope questions (its lexicon only knows the theme vocabulary).

## 5. Robustness
- Three typos change BM25's top 10 a lot: 0.45 of it stays; nDCG@10 -0.318. Hybrid + rerank: 0.59 kept, nDCG@10 -0.127 (`reports/robustness.md`).
- A paraphrase keeps 0.53 of BM25's top 10 and 0.65 of hybrid + rerank's; the labels were pooled from the original wording, so the nDCG drops are upper bounds.
- GPU inference is not bitwise reproducible: averages are stable, a single review can vary slightly.

## 6. Validity of the labels and cost
- Most test labels are LLM labels (declared): ChatGPT agrees with the human on 52 pairs with kappa 0.42 (3 levels); the local Qwen judge: 0.39 (`reports/llm_judge.md`). 52 pairs give wide intervals.
- Sentence roles: 288 errors of 1135 test sentences (scibert); the largest category is 'no cue' (156), sentences whose role depends on their position in the abstract (`reports/roles_errors.md`); reading the neighbouring sentences gives 0.794 macro-F1 instead of 0.749, but the pipeline still uses the sentence-alone model.
- Cost: a full review takes about 215 s of reading and 159 s of synthesis on a laptop GPU (4-bit 7B models, `reports/review_eval.md`); Bronze answers in under a second.
