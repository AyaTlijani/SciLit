# Annotation guide — SciLit

Three label sets were made for the evaluation. The same instructions were given to the human and to the LLM annotator.
Agreement is computed by `python -m scilit.evaluation.agreement` (Cohen's kappa) → `reports/agreement.md`.

## 1. Relevance of a paper to a question (retrieval test labels)

**Unit:** one (question, paper) pair, shown as the question + the paper's title and abstract.
**Pool:** for each of the 30 test questions, the top 10 papers of every search method, merged and shuffled, so the
annotator cannot tell which system found the paper (`python -m scilit.evaluation.judge pool`).

| Grade | Meaning | Example for "LoRA versus full fine-tuning in low-resource settings" |
| --- | --- | --- |
| 2 relevant | directly about the question: it would be cited in the answer | a paper comparing LoRA and full fine-tuning on small datasets |
| 1 partly relevant | related, not central | a paper proposing another adapter method, comparing it to LoRA |
| 0 not relevant | not about the question | a paper on LoRa radio networks |

Rules: judge from the title and abstract only; do not guess from the venue or the authors; one answer per pair.

**Who:** ChatGPT labelled the 530 pooled pairs (`labels/qrels_chatgpt.tsv`, declared as LLM labels). A human labelled
52 random pairs again without seeing ChatGPT's answers (`python -m scilit.evaluation.judge label 50`,
`labels/qrels.tsv`). Kappa: 0.64 on any relevance vs none, 0.42 on the 3 levels. Claude labelled the same 530
pairs blind with these instructions (`labels/qrels_claude.tsv`, declared); kappa with the human 0.48 (3 levels),
0.63 (relevant vs not).

## 2. Section type of a heading

**Unit:** one heading, shown with its parent heading and the first sentence of its section, never the rule's answer
(`python -m scilit.evaluation.bronze_eval sections-export`).
**Labels:** abstract, introduction, related_work, method, experiments, results, discussion, conclusion, limitations,
ethics, acknowledgements, references, appendix, other. A section is typed by what it contains: "4 Our Approach" is
method; "B.5 Object Insertion" under "B More Results" is appendix if it is in the appendix part of the paper.
**Who:** Claude (LLM, declared). 75 dev + 75 test headings.

## 3. Is a sentence supported by its sources (verifier test set)

**Unit:** a sentence and the source sentences it cites (`labels/verify/items.jsonl`).

| Label | Meaning |
| --- | --- |
| S supported | every fact of the sentence (numbers, conditions, methods, what it applies to) is stated or directly implied |
| P partly | the main point is there, but something is added, changed or generalised |
| N not supported | the sources do not say it |
| C contradicted | the sources say the opposite |

Scoring treats S as supported and P, N, C as not supported. 60 of the 113 items are traps built from real
sentences (number changed, entity swapped, finding reversed…), so their label is also known by construction.
**Who:** ChatGPT (`sheet_chatgpt.csv`, declared). Human sheets (`sheet_A.csv`, `sheet_B.csv`) were prepared for two
annotators; when they are filled, `review_eval verify-score --labels human` scores the verifiers against them.
