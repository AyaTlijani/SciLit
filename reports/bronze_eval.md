# Bronze evaluation (classical components only)

Every number below comes from `python -m scilit.evaluation.bronze_eval run` on the frozen test files (hashes at the end). Rules and thresholds were set on dev data only. No neural model is loaded.

## Table 1 — Results per component on the frozen test set

| Component | Lot | Bronze method | Trivial baseline | Metric | Baseline | Bronze | N test |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Retrieval (EN) | D | BM25 | random ranking | Recall@10 (↑) | 0.009 | 0.652 | 30 queries |
| Retrieval (EN) | D | BM25 | random ranking | MRR (↑) | 0.03 | 0.95 | 30 queries |
| Retrieval (FR) | D | lexicon translation + BM25 | BM25 without lexicon | Recall@10 (↑) | 0.047 | 0.483 | 30 queries |
| Retrieval (AR) | D | lexicon translation + BM25 | BM25 without lexicon | Recall@10 (↑) | 0.057 | 0.352 | 30 queries |
| Retrieval (TN) | D | lexicon translation + BM25 | BM25 without lexicon | Recall@10 (↑) | 0.187 | 0.469 | 30 queries |
| Language identification | E | script + function-word rules | majority (EN) | accuracy (↑) | 0.25 | 0.958 | 120 questions |
| Sections | B | heading lexicon + inheritance | majority (appendix) | macro-F1 (↑) | 0.025 | 0.779 | 75 headings |
| Claims (sentence roles) | B | cue patterns | majority (method) | macro-F1 (↑) | 0.095 | 0.357 | 1135 sentences |
| Claims (sentence roles) | C | TF-IDF 1-2 grams + logistic regression | majority (method) | macro-F1 (↑) | 0.095 | 0.691 | 1135 sentences |
| Review by template | D | BM25 + quoted sentences | — | references that exist (↑) | — | 1.0 | 733 references |
| Out-of-scope rule (EN) | E | IDF-weighted coverage ≥ 0.557 (chosen on dev) | always answer | balanced accuracy (↑) | 0.5 | 0.817 | 30 in + 30 out |

Rule components on dev and test separately (macro-F1):

| Component | dev | test |
| --- | --- | --- |
| Sections (rules) | 0.789 (n=75) | 0.779 (n=75) |
| Claims (cue patterns) | 0.278 (n=2003) | 0.357 (n=1135) |

Bronze pipeline on the 30 English test questions: 7.93 quoted sentences per review, 0.583 of the papers read judged relevant, latency 0.49 s (max 0.96 s); in-scope questions answered 30/30, out-of-scope questions abstained 19/30.

## Table 2 — Results per language (the same 30 test questions in four versions)

| Component | Metric | EN | FR | AR | TN (arabizi) |
| --- | --- | --- | --- | --- | --- |
| Retrieval, BM25 alone | Recall@10 | 0.652 | 0.047 | 0.057 | 0.187 |
| Retrieval, lexicon + BM25 | Recall@10 | — | 0.483 | 0.352 | 0.469 |
| Retrieval, lexicon + BM25 | MRR | 0.95 | 0.756 | 0.577 | 0.69 |
| Language identification | accuracy | 30/30 | 30/30 | 30/30 | 25/30 |
| Bronze pipeline | questions answered | 30/30 | 12/30 | 30/30 | 20/30 |
| Bronze pipeline | scope threshold (dev) | 0.557 | 0.482 | 0.003 | 0.284 |
| Out-of-scope test | questions refused | 19/30 | 30/30 | 25/30 | 23/30 |
| Out-of-scope test | refused, everyday | 14/15 | 15/15 | 15/15 | 14/15 |
| Out-of-scope test | refused, near miss | 5/15 | 15/15 | 10/15 | 9/15 |
| Scope rule | balanced accuracy | 0.817 | 0.7 | 0.917 | 0.717 |
| Bronze pipeline | papers read judged relevant | 0.583 | 0.192 | 0.302 | 0.329 |

AR and TN questions are translations of the English test questions written by an LLM (declared); the lexicon was built from configs/themes.yaml only. Out-of-scope test questions: labels/scope_test.tsv (everyday questions, and near misses from other sciences that share vocabulary with the corpus).

## Table 3 — Error analysis

761 errors, one per row in `reports/bronze_errors.csv` (input, output, reference, category).

| Component | Category | Count | Example | Correction idea |
| --- | --- | --- | --- | --- |
| claims (patterns) | no cue word: defaulted to background | 407 | These techniques, although working well, fail to explicitly… → background | learned classifier (TF-IDF, then SciBERT) |
| claims (patterns) | objective cue fired on another role | 88 | In this paper, we utilize recurrent neural networks (RNNs) … → objective [cue: in this paper] | position of the cue in the sentence; cue lists per section type |
| claims (patterns) | result cue fired on another role | 54 | With the availability of RGB-D cameras, it is expected that… → result [cue: improv] | position of the cue in the sentence; cue lists per section type |
| claims (patterns) | method cue fired on another role | 30 | Simulation results prove our method to be effective in solv… → method [cue: our method] | position of the cue in the sentence; cue lists per section type |
| language id | TN question detected as FR | 3 | masked language modeling wala pré-entraînement autorégressif → FR | more Tunisian function words, measured on a dev set |
| language id | TN question detected as EN | 2 | dependency parsing neuronal b biaffine attention → EN | more Tunisian function words, measured on a dev set |
| retrieval | relevant paper ranked below 10 | 98 | How does subword tokenization such as BPE handle rare and u… → missed: Jamo-Level Subword Tokenization in L… | more candidates per paper (k), or the dense addition |
| retrieval | query words matched, different topic | 25 | How does subword tokenization such as BPE handle rare and u… → #7 adaptNMT: an open-source, language-agnost… | phrase matching (bigrams) for multi-word terms |
| retrieval | AR: translated terms too generic | 6 | هل تُرمّز النماذج اللغوية المدربة مسبقاً البنية النحوية؟ → -> 'pretrained language model'; #1 ATLANTIC:… | extend the lexicon; better Arabic stemming |
| retrieval | match inside a related-work section | 4 | Comparison of word2vec, GloVe and fastText word embeddings → #6 Evaluation of sentence embeddings in down… | lower weight for related-work passages |
| retrieval | FR: translated terms too generic | 2 | Comment les plongements basés sur les sous-mots améliorent-… → -> 'embeddings bases subword ameliorent-ils … | extend the lexicon beyond theme vocabulary |
| retrieval | TN: translated terms too generic | 1 | kifech el embeddings eli mabniyin 3al subwords y7asnou el r… → -> 'embeddings mabniyin subwords y7asnou rep… | Tunisian spelling variants in the lexicon |
| sections | lexicon keyword points to another type | 18 | 3. Many-shot Learning without Human-Written Rationales > 3.… → method | order of lexicon rules; position of the section in the paper |
| sections | heading word unknown to the lexicon -> inherited parent type | 13 | B. More Results > B.5. Object Insertion → results | learn types from section content (TF-IDF on first sentences) |
| sections | heading word unknown to the lexicon -> other | 8 | 4 REASONING SCORER: ROSCOE → other | learn types from section content (TF-IDF on first sentences) |
| sections | inside appendix: forced to appendix | 2 | Method → appendix | stop forcing appendix type for numbered appendix sections |

## Frozen test files

| File | SHA-256 (16) | Frozen on | Unchanged |
| --- | --- | --- | --- |
| labels/queries.tsv | a4d1161dbec1afe0 | 2026-10-24 | yes |
| labels/qrels_chatgpt.tsv | 785a5d8a9f336286 | 2026-10-24 | yes |
| labels/qrels.tsv | dde90a256c591bc7 | 2026-10-24 | yes |
| configs/splits.json | c7d4676f2fa7803c | 2026-10-22 | yes |
| labels/heldout.tsv | e9fb0d9ceecdc35c | 2026-10-26 | yes |
| labels/dev_scope.tsv | 2ec3a09a38d8d381 | 2026-10-26 | yes |
| labels/sections/headings.csv | bfa62b98257e9d3f | 2026-10-26 | yes |
| labels/sections/key.jsonl | f50c9526176f8ec6 | 2026-10-26 | yes |
| labels/verify/items.jsonl | 7ff65d02239bff97 | 2026-10-26 | yes |
| labels/verify/sheet_chatgpt.csv | 10f409afb24fe149 | 2026-10-26 | yes |
| data/external/csabstruct/test.jsonl | de6dfac6e8efed84 | 2026-10-24 | yes |
| data/external/scicite/test.parquet | 94e84eb392c4977d | 2026-10-24 | yes |
| labels/queries_multi.tsv | c80d556e12c7c206 | 2026-11-07 | yes |
| labels/dev_scope_multi.tsv | a961a20ff02db3f7 | 2026-11-07 | yes |
| labels/scope_test.tsv | d7084e310a27fe5f | 2026-11-07 | yes |
| labels/qrels_claude.tsv | 35967f54a5c6b001 | 2026-11-07 | yes |
| labels/robustness/paraphrases.tsv | cf1d2e915f29c1ca | 2026-11-21 | yes |
| labels/inconsistency/perturbations.jsonl | dac2904481e26e57 | 2026-11-21 | yes |
