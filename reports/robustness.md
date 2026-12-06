# Robustness: invariance tests of retrieval (Gold)

30 test questions; each perturbation should leave the results unchanged (INV). overlap@10 = share of the original top-10 papers still in the top 10. Labels: ChatGPT (LLM labels). p = paired bootstrap on nDCG@10, perturbed vs original.

| Method | Perturbation | overlap@10 (mean / min) | Recall@10 | Δ Recall@10 | nDCG@10 | Δ nDCG@10 | p |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bm25 | original | 1.0 / 1.0 | 0.652 | +0.000 | 0.823 | +0.000 | — |
| bm25 | paraphrase | 0.533 / 0.2 | 0.542 | -0.110 | 0.623 | -0.201 | 0.0 |
| bm25 | typo1 | 0.667 / 0.2 | 0.559 | -0.093 | 0.685 | -0.138 | 0.0 |
| bm25 | typo3 | 0.447 / 0.0 | 0.395 | -0.257 | 0.506 | -0.318 | 0.0 |
| bm25 | case | 1.0 / 1.0 | 0.652 | +0.000 | 0.823 | +0.000 | 1.0 |
| dense | original | 1.0 / 1.0 | 0.621 | +0.000 | 0.786 | +0.000 | — |
| dense | paraphrase | 0.66 / 0.3 | 0.554 | -0.066 | 0.69 | -0.096 | 0.0 |
| dense | typo1 | 0.82 / 0.5 | 0.579 | -0.042 | 0.723 | -0.063 | 0.0062 |
| dense | typo3 | 0.56 / 0.2 | 0.474 | -0.147 | 0.584 | -0.202 | 0.0 |
| dense | case | 0.893 / 0.6 | 0.59 | -0.031 | 0.752 | -0.034 | 0.0 |
| hybrid | original | 1.0 / 1.0 | 0.654 | +0.000 | 0.818 | +0.000 | — |
| hybrid | paraphrase | 0.61 / 0.3 | 0.577 | -0.076 | 0.687 | -0.131 | 0.0 |
| hybrid | typo1 | 0.717 / 0.4 | 0.596 | -0.058 | 0.737 | -0.081 | 0.0 |
| hybrid | typo3 | 0.487 / 0.0 | 0.489 | -0.165 | 0.586 | -0.232 | 0.0 |
| hybrid | case | 0.927 / 0.6 | 0.617 | -0.037 | 0.795 | -0.023 | 0.0004 |
| hybrid_rerank | original | 1.0 / 1.0 | 0.684 | +0.000 | 0.827 | +0.000 | — |
| hybrid_rerank | paraphrase | 0.647 / 0.4 | 0.609 | -0.075 | 0.718 | -0.109 | 0.0 |
| hybrid_rerank | typo1 | 0.79 / 0.5 | 0.648 | -0.036 | 0.788 | -0.039 | 0.002 |
| hybrid_rerank | typo3 | 0.593 / 0.1 | 0.585 | -0.099 | 0.7 | -0.127 | 0.0 |
| hybrid_rerank | case | 0.9 / 0.6 | 0.655 | -0.029 | 0.804 | -0.023 | 0.085 |

Caveat: the labels were pooled from the ORIGINAL questions, so a paper that only a perturbed question finds is unjudged and counted as not relevant; the Δ columns are an upper bound on the loss, overlap@10 needs no label.

Examples of perturbed questions (q01):

- original: How does subword tokenization such as BPE handle rare and unseen words?
- paraphrase: How do subword methods like byte pair encoding deal with rare or out-of-vocabulary words?
- typo1: How does subword tokenization such as BPE handle rare and unsene words?
- typo3: How does subword tokenization suuch as BPE handle rsre and unseen wordds?
- case: how does subword tokenization such as bpe handle rare and unseen words

Paraphrases: written by Claude, declared in `AI_USAGE.md`; typos and case: rule-based, seed 0.
