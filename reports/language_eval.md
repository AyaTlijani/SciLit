# Transfer to French, Arabic, Tunisian and abstention by language (Gold)

## Retrieval (30 test questions, Recall@10; in brackets: share of the English score kept)

| System | EN | FR | AR | TN |
| --- | --- | --- | --- | --- |
| Bronze (lexicon + BM25) | 0.652 | 0.483 (74%) | 0.352 (54%) | 0.469 (72%) |
| hybrid_rerank | 0.684 | 0.486 (71%) | 0.415 (61%) | 0.457 (67%) |
| multi-query | 0.651 | 0.592 (91%) | 0.521 (80%) | 0.560 (86%) |

Bronze EN = plain BM25 (no translation needed). Source: `reports/retrieval_eval.md`.

## Out-of-scope rule (Bronze), per language

| | EN | FR | AR | TN |
| --- | --- | --- | --- | --- |
| in-scope answered | 30/30 | 12/30 | 30/30 | 20/30 |
| out-of-scope refused | 19/30 | 30/30 | 25/30 | 23/30 |
| balanced accuracy | 0.817 | 0.7 | 0.917 | 0.717 |

Full-pipeline abstention: run `python -m scilit.evaluation.language_eval --abstention` (Ollama).
