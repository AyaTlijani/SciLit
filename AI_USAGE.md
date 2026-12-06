# Declaration of AI assistant use

| Assistant | Used for | How the output was checked |
| --- | --- | --- |
| Claude (Anthropic) | Help with code, debugging, tests, analysis of results, documentation | Every change run and evaluated on the frozen test sets; numbers reported only from the scripts' outputs |
| ChatGPT (OpenAI) | Relevance labels for retrieval (`labels/qrels_chatgpt.tsv`), labels of the verifier test set (`labels/verify/sheet_chatgpt.csv`) | Declared as LLM labels in every report; 52 retrieval pairs also labelled by a human (`python -m scilit.evaluation.agreement`) |
| Claude (Anthropic) | Labels of 150 section headings (`labels/sections/headings.csv`) | Declared as LLM labels in `reports/bronze_eval.md` |
| Claude (Anthropic) | Arabic and Tunisian versions of the 30 test questions (`labels/queries_multi.tsv`); multilingual dev questions for the scope rule (`labels/dev_scope_multi.tsv`); translations in the Bronze lexicon (`configs/lexicon_nlp.tsv`, English side taken from `configs/themes.yaml` only) | Declared in `scilit/experiments.md` (exp_015, exp_016); the lexicon's English side is checked by a test |
| Claude (Anthropic) | Second set of relevance labels on the same 530 pool pairs, judged blind (`labels/qrels_claude.tsv`); the 120 out-of-scope test questions (`labels/scope_test.tsv`) | Agreement with the human labels measured (`reports/agreement.md`); declared in exp_022 and exp_023 |
| Claude (Anthropic) | One paraphrase per test question for the invariance tests (`labels/robustness/paraphrases.tsv`) | Frozen before any scoring; declared in exp_027 and in `reports/robustness.md`; to be read by a person for meaning |
| Qwen2.5-7B (local, part of SciLit) | Relevance and support labels used ONLY to validate it as a judge (`labels/qrels_qwen.tsv`, `labels/verify/sheet_qwen.csv`) | Compared with the human labels (`reports/llm_judge.md`); never used as test labels |

Not AI-made: the perturbations of `labels/inconsistency/perturbations.jsonl` and the typos of the invariance tests are
produced by rules (seed 0); their labels hold by construction. No human label sheet was filled by an assistant.

Models used inside the system (Qwen2.5-7B, Bespoke-MiniCheck-7B, BGE-M3, bge-reranker-v2-m3, SciBERT, DeBERTa-v3)
are components of SciLit, not assistants; they are described in `docs/model_cards.md`. The Bronze pipeline and its
demo use none of them.
