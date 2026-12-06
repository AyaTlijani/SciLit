# Retrieval evaluation (Part 12a)

30 test queries · labels: `labels\qrels_claude.tsv`

## Standard (unjudged = not relevant)

| System | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- |
| bm25 (EN) | 0.715 | 0.818 | 0.746 |
| dense (EN) | 0.822 | 0.804 | 0.711 |
| hybrid (EN) | 0.818 | 0.775 | 0.745 |
| hybrid_rerank (EN) | 0.807 | 0.889 | 0.755 |
| hybrid_rerank (FR) | 0.697 | 0.701 | 0.595 |
| hybrid_rerank (AR) | 0.629 | 0.646 | 0.501 |
| hybrid_rerank (TN) | 0.672 | 0.656 | 0.531 |
| bm25_lex (FR, Bronze) | 0.472 | 0.549 | 0.521 |
| bm25_lex (AR, Bronze) | 0.419 | 0.427 | 0.370 |
| bm25_lex (TN, Bronze) | 0.546 | 0.498 | 0.514 |

## Condensed (unjudged papers removed before scoring, Sakai 2007)

| System | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- |
| bm25 (EN) | 0.715 | 0.819 | 0.746 |
| dense (EN) | 0.822 | 0.804 | 0.711 |
| hybrid (EN) | 0.818 | 0.775 | 0.745 |
| hybrid_rerank (EN) | 0.807 | 0.889 | 0.755 |
| hybrid_rerank (FR) | 0.762 | 0.736 | 0.694 |
| hybrid_rerank (AR) | 0.718 | 0.715 | 0.648 |
| hybrid_rerank (TN) | 0.780 | 0.722 | 0.677 |
| bm25_lex (FR, Bronze) | 0.535 | 0.657 | 0.661 |
| bm25_lex (AR, Bronze) | 0.567 | 0.609 | 0.573 |
| bm25_lex (TN, Bronze) | 0.627 | 0.548 | 0.658 |

Paired bootstrap (10,000 resamples over queries), hybrid_rerank vs bm25 on nDCG@10: p = 0.3602
