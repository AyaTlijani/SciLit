# Agreement: human vs ChatGPT relevance labels

52 (query, paper) pairs judged by both annotators, drawn at random from the pool (`python -m scilit.evaluation.judge label`). Guide: `docs/annotation_guide.md`.

| Scale | Agreement | Cohen's kappa |
| --- | --- | --- |
| 3 levels (0 / 1 / 2) | 0.62 | 0.42 |
| binary: any relevance (1-2) vs none (0) | 0.87 | 0.64 |
| binary: relevant (2) vs not (0-1), the cut Recall@10 uses | 0.71 | 0.42 |

Most disagreements are 1 vs 2 (partly vs fully relevant); the two annotators almost never disagree on whether a paper is on topic at all.

## Confusion (3 levels)

| human \ ChatGPT | 0 | 1 | 2 |
| --- | --- | --- | --- |
| 0 | 9 | 4 | 2 |
| 1 | 1 | 9 | 9 |
| 2 | 0 | 4 | 14 |

## Second LLM annotator: Claude

Claude judged the same pool blind (without seeing the human or ChatGPT labels), with the same guide.

| Pair | Pairs | 3 levels: agreement / kappa | any vs none: agreement / kappa | relevant vs not: agreement / kappa |
| --- | --- | --- | --- | --- |
| Claude vs human | 52 | 0.65 / 0.48 | 0.81 / 0.58 | 0.85 / 0.63 |
| ChatGPT vs human | 52 | 0.62 / 0.42 | 0.87 / 0.64 | 0.71 / 0.42 |
| Claude vs ChatGPT | 530 | 0.49 / 0.26 | 0.73 / 0.35 | 0.70 / 0.39 |

Share of pool pairs graded 2 (relevant): ChatGPT 0.50, Claude 0.23, human 0.35 (on its 52 pairs).

### Confusion (3 levels), human vs Claude

| human \ Claude | 0 | 1 | 2 |
| --- | --- | --- | --- |
| 0 | 13 | 2 | 0 |
| 1 | 8 | 10 | 1 |
| 2 | 0 | 7 | 11 |
