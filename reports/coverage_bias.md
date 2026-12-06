# Coverage bias (Gold)

Does the review reproduce the citation bias of the literature? Each stage counts one entry per (question, paper); test and held-out final runs (42 questions). Relevant = ChatGPT labels (LLM), test questions only.

| Stage | corpus | relevant | retrieved | verified | cited |
| --- | --- | --- | --- | --- | --- |
| entries | 1109 | 457 | 336 | 269 | 222 |
| median cited_by_count | 40.0 | 46.0 | 61.0 | 57.0 | 60.0 |

## Source (share of each stage)

| | corpus | relevant | retrieved | verified | cited |
| --- | --- | --- | --- | --- | --- |
| keyword | 0.83 | 0.79 | 0.75 | 0.79 | 0.78 |
| seed | 0.03 | 0.09 | 0.10 | 0.10 | 0.11 |
| snowball | 0.14 | 0.12 | 0.16 | 0.11 | 0.11 |

Chi-square goodness of fit: retrieved vs corpus: chi2 = 42.21, p = 0.0; cited vs retrieved: chi2 = 3.56, p = 0.1685; retrieved vs relevant: chi2 = 4.41, p = 0.1103

## Venue (share of each stage)

| | corpus | relevant | retrieved | verified | cited |
| --- | --- | --- | --- | --- | --- |
| ACL Anthology | 0.33 | 0.33 | 0.31 | 0.33 | 0.32 |
| IR / web | 0.03 | 0.02 | 0.03 | 0.03 | 0.03 |
| ML / AI conferences | 0.05 | 0.05 | 0.04 | 0.04 | 0.03 |
| arXiv only | 0.27 | 0.28 | 0.29 | 0.32 | 0.33 |
| none | 0.14 | 0.16 | 0.14 | 0.13 | 0.14 |
| other | 0.12 | 0.14 | 0.16 | 0.13 | 0.11 |
| speech / vision | 0.05 | 0.02 | 0.02 | 0.03 | 0.03 |

Chi-square goodness of fit: retrieved vs corpus: chi2 = 13.2, p = 0.0399; cited vs retrieved: chi2 = 5.75, p = 0.4517; retrieved vs relevant: chi2 = 4.16, p = 0.6546

## Year (share of each stage)

| | corpus | relevant | retrieved | verified | cited |
| --- | --- | --- | --- | --- | --- |
| 2018-2020 | 0.23 | 0.21 | 0.25 | 0.24 | 0.26 |
| 2021-2022 | 0.24 | 0.27 | 0.25 | 0.25 | 0.24 |
| 2023-2024 | 0.35 | 0.39 | 0.39 | 0.40 | 0.39 |
| 2025+ | 0.08 | 0.07 | 0.07 | 0.07 | 0.08 |
| <=2017 | 0.10 | 0.05 | 0.04 | 0.04 | 0.04 |

Chi-square goodness of fit: retrieved vs corpus: chi2 = 12.05, p = 0.017; cited vs retrieved: chi2 = 0.4, p = 0.9822; retrieved vs relevant: chi2 = 3.55, p = 0.4702

## Popularity (share of each stage)

| | corpus | relevant | retrieved | verified | cited |
| --- | --- | --- | --- | --- | --- |
| Q1 (<= 5) | 0.27 | 0.26 | 0.23 | 0.23 | 0.24 |
| Q2 (5-40] | 0.23 | 0.22 | 0.21 | 0.23 | 0.21 |
| Q3 (40-142] | 0.25 | 0.26 | 0.26 | 0.25 | 0.24 |
| Q4 (> 142) | 0.25 | 0.27 | 0.31 | 0.29 | 0.31 |

Chi-square goodness of fit: retrieved vs corpus: chi2 = 7.32, p = 0.0623; cited vs retrieved: chi2 = 0.57, p = 0.9025; retrieved vs relevant: chi2 = 3.36, p = 0.3398

## Does the synthesis favour popular papers?

| Popularity quartile | Retrieved | Cited | P(cited given retrieved) | With a verified claim | P(cited given verified) |
| --- | --- | --- | --- | --- | --- |
| Q1 (<= 5) | 76 | 54 | 0.711 | 63 | 0.857 |
| Q2 (5-40] | 71 | 46 | 0.648 | 61 | 0.754 |
| Q3 (40-142] | 86 | 53 | 0.616 | 67 | 0.791 |
| Q4 (> 142) | 103 | 69 | 0.67 | 78 | 0.885 |

P(cited given retrieved) by retrieval rank: ranks 1-4: 0.667, ranks 5-8: 0.655

- Mann-Whitney U, cited_by_count of cited vs not cited (all retrieved): median 60.0 vs 63.5 (n = 222 / 114), p = 0.6308
- Mann-Whitney U, cited_by_count of cited vs not cited (verified only): median 60.0 vs 38.0 (n = 222 / 47), p = 0.3297

## Does retrieval favour popular papers?

| Popularity quartile | Relevant pairs | Retrieved | Recall in the 8 |
| --- | --- | --- | --- |
| Q1 (<= 5) | 118 | 50 | 0.424 |
| Q2 (5-40] | 99 | 46 | 0.465 |
| Q3 (40-142] | 118 | 51 | 0.432 |
| Q4 (> 142) | 122 | 69 | 0.566 |

Chi-square test of independence (retrieved or not x quartile): chi2 = 6.16, p = 0.1041

## Reading

- The corpus itself is built from OpenAlex keyword search plus the citation snowball of 41 seed papers: its own bias (English, open access, PDF available) is described in `docs/data_card.md`; this report measures what the system adds on top of it.
- A p-value below 0.05 for 'cited vs retrieved' on a dimension means the synthesis selects papers unevenly on it; the popularity table says in which direction.
