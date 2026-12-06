# Retrieval evaluation (Part 12a)

30 test queries · labels: `labels/qrels_chatgpt.tsv`

## Standard (unjudged = not relevant)

| System | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- |
| bm25 (EN) | 0.652 | 0.950 | 0.823 |
| dense (EN) | 0.621 | 0.888 | 0.786 |
| hybrid (EN) | 0.654 | 0.883 | 0.818 |
| hybrid_rerank (EN) | 0.684 | 0.928 | 0.827 |
| hybrid_rerank (FR) | 0.486 | 0.864 | 0.634 |
| bm25, fixed-size chunks | 0.513 | 0.893 | 0.673 |
| hybrid_rerank (AR) | 0.415 | 0.825 | 0.522 |
| hybrid_rerank (TN) | 0.457 | 0.796 | 0.570 |
| bm25_lex (FR, Bronze) | 0.483 | 0.756 | 0.581 |
| bm25_lex (AR, Bronze) | 0.352 | 0.577 | 0.408 |
| bm25_lex (TN, Bronze) | 0.469 | 0.690 | 0.570 |
| multi (EN) | 0.651 | 0.894 | 0.786 |
| multi (FR) | 0.592 | 0.928 | 0.737 |
| multi (AR) | 0.521 | 0.827 | 0.609 |
| multi (TN) | 0.560 | 0.917 | 0.667 |

## Condensed (unjudged papers removed before scoring, Sakai 2007)

| System | Recall@10 | MRR | nDCG@10 |
| --- | --- | --- | --- |
| bm25 (EN) | 0.652 | 0.950 | 0.823 |
| dense (EN) | 0.621 | 0.888 | 0.786 |
| hybrid (EN) | 0.654 | 0.883 | 0.818 |
| hybrid_rerank (EN) | 0.684 | 0.928 | 0.827 |
| hybrid_rerank (FR) | 0.595 | 0.894 | 0.770 |
| bm25, fixed-size chunks | 0.649 | 0.903 | 0.810 |
| hybrid_rerank (AR) | 0.560 | 0.894 | 0.719 |
| hybrid_rerank (TN) | 0.593 | 0.883 | 0.737 |
| bm25_lex (FR, Bronze) | 0.607 | 0.878 | 0.754 |
| bm25_lex (AR, Bronze) | 0.506 | 0.839 | 0.639 |
| bm25_lex (TN, Bronze) | 0.609 | 0.837 | 0.756 |
| multi (EN) | 0.708 | 0.894 | 0.834 |
| multi (FR) | 0.686 | 0.928 | 0.830 |
| multi (AR) | 0.666 | 0.917 | 0.808 |
| multi (TN) | 0.698 | 0.950 | 0.829 |

Paired bootstrap (10,000 resamples over queries), hybrid_rerank vs bm25 on nDCG@10: p = 0.4231
Paired bootstrap, multi vs hybrid_rerank (EN) on Recall@10: p = 0.9209
Paired bootstrap, multi vs hybrid_rerank (EN) on nDCG@10: p = 0.9952
Paired bootstrap, multi vs hybrid_rerank (FR) on Recall@10: p = 0.0000
Paired bootstrap, multi vs hybrid_rerank (AR) on Recall@10: p = 0.0000
Paired bootstrap, multi vs hybrid_rerank (TN) on Recall@10: p = 0.0000
