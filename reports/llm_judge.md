# LLM judge (Qwen2.5-7B) validated against human labels (Gold)

Qwen judged every pair with the annotators' own instructions; its labels are LLM labels (`labels/qrels_qwen.tsv`, `labels/verify/sheet_qwen.csv`) and are never used as test labels. 95% intervals: bootstrap over pairs.

## Relevance (0 / 1 / 2)

| Pair | N | 3 levels: agr. / kappa [95% CI] | any vs none: agr. / kappa [95% CI] | relevant vs not: agr. / kappa [95% CI] |
| --- | --- | --- | --- | --- |
| Qwen vs human | 52 | 0.6 / 0.39 [0.18, 0.59] | 0.77 / 0.39 [0.1, 0.65] | 0.81 / 0.6 [0.35, 0.81] |
| ChatGPT vs human | 52 | 0.62 / 0.42 [0.21, 0.62] | 0.87 / 0.64 [0.37, 0.86] | 0.71 / 0.42 [0.17, 0.65] |
| Claude vs human | 52 | 0.65 / 0.48 [0.29, 0.66] | 0.81 / 0.58 [0.34, 0.8] | 0.85 / 0.63 [0.4, 0.84] |
| Qwen vs Claude (pool) | 530 | 0.56 / 0.35 [0.29, 0.41] | 0.73 / 0.41 [0.33, 0.49] | 0.79 / 0.52 [0.45, 0.59] |
| Qwen vs ChatGPT (pool) | 530 | 0.55 / 0.32 [0.26, 0.38] | 0.75 / 0.29 [0.2, 0.37] | 0.73 / 0.46 [0.38, 0.53] |

Share of pool pairs Qwen grades 2: 0.37 (ChatGPT 0.50, Claude 0.23, human 0.35 on its 52 pairs; `reports/agreement.md`).

## Support (S / P / N / C) on the verifier items

| Pair | N | kappa 4 labels | kappa supported vs not [95% CI] | agreement (binary) |
| --- | --- | --- | --- | --- |
| Qwen vs chatgpt | 113 | 0.36 | 0.56 [0.42, 0.7] | 0.78 |

Human sheets `labels/verify/sheet_A.csv` and `sheet_B.csv`: rows appear here once they are filled.

Teacher / human check: `labels\judge\sheet_teacher.csv` (40 pool pairs outside the 52, half where Qwen and ChatGPT disagree, label column empty). Fill the label column, then run `python -m scilit.evaluation.llm_judge --report`.

Decision rule fixed before the run: the Qwen judge is usable as a relevance annotator only if its kappa with the human on the binary 'any vs none' cut is at least ChatGPT's; otherwise it is reported and not used.
Verdict: kappa 0.39 vs ChatGPT 0.64 -> not used as an annotator.
