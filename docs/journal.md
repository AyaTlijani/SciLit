# Project journal — SciLit (P6)

Project lead: Omar Naceur. Lots: A data (Mariem Toumi), B rules (Wael Raddaoui), C representations (Sirine Nouira),
D retrieval and output (Belsem Bellanes), E integration (Aya Tlijani). Every experiment: `scilit/experiments.md`.

## Log

| Date | What happened | Decision |
| --- | --- | --- |
| 2026-10-08 | Repository and structure | Build Bronze first, add a model only where Bronze shows a measured limit |
| 2026-10-22 | Corpus built: 1,109 papers, 331,566 sentences | Own rule-based PDF parser; test papers split and frozen |
| 2026-10-24 | 30 test questions, pooled ChatGPT labels, 52 human labels | Declare LLM labels; check them with kappa |
| 2026-10-24 | Retrieval ablation: BM25 strong in English, near zero in French | Dense multilingual search as the addition |
| 2026-10-25 | 12.7 % of CSAbstruct test sentences found in train | Deduplicate; every classifier score re-run |
| 2026-10-25 | First review: 60 % of sentences supported | Read the failures one by one |
| 2026-10-26 | Plan-then-write: 95 % vs 53 % (single call), held-out 93 % | Keep plan-then-write; planner bias found, every claim assigned |
| 2026-10-26 | Verifier test set: DeBERTa accepts 33 % of wrong sentences, MiniCheck 8 % | MiniCheck by default |
| 2026-10-26 | Bronze evaluation, scope rule tuned on dev | Bronze mode in the interface with a trace |
| 2026-10-28 | Revue Bronze presented. Feedback: too much beyond Bronze, focus on the baseline | Complete every Bronze deliverable |
| 2026-11-07 | Three additions built: multi-query search, PDF tables as evidence, stance meter | Measure each against the system without it before keeping it |
| 2026-11-07 | Bronze multilingual: lexicon + language rules; per-language results; Table 3 with fixes; cards; frozen manifest; tests and CI; one-command final evaluation | — |
| 2026-11-21 | Gold: research question answered from the saved runs (0 invented references; verification costs 10 % of the claims with plan-then-write, 42 % with a single call); coverage bias, inconsistency detector, invariance tests, LLM judge, role errors, bert-base baseline, languages, quantified limitations | Run `final_eval --gold` on the GPU machine; fill the human sheets |
| 2026-11-22 | Gold run on the GPU machine: Qwen judge rejected by the pre-set rule (kappa 0.39 vs 0.64), bert-base 0.728 vs SciBERT 0.749, neural search more robust to typos; two follow-ups from the error analyses: context-aware sentence roles, focused abstract checker | Fill the human sheets |

## Kanban

**Done**
- [x] Corpus, parser, chunks, indexes
- [x] Test sets frozen with hashes (`configs/frozen.json`)
- [x] Bronze components measured against baselines, per language (EN, FR, AR, TN)
- [x] Error analysis: 761 categorised errors, correction ideas
- [x] Reproduction: SciCite 0.855 vs 0.8549
- [x] Full pipeline with verification, held-out check
- [x] Cards (system, data, models), annotation guide, kappa script
- [x] Automated tests and CI

- [x] Gold analyses written and tested (`final_eval --gold`), CPU parts run (exp_024–030)

**To do**
- [x] Run `python -m scilit.evaluation.final_eval --gold` on the GPU machine
- [ ] Context-aware roles (exp_031) and focused abstract checker (exp_032)
- [ ] Fill the human sheets: `labels/inconsistency/sheet_human.csv`, `labels/judge/sheet_teacher.csv`, `reports/roles_errors.csv`
- [ ] Run `python -m scilit.evaluation.final_eval` on the GPU machine and commit the reports
- [ ] Human labels for the verifier sheets (`labels/verify/sheet_A.csv`, `sheet_B.csv`)
- [ ] Bronze lexicon beyond theme vocabulary (measured on a dev set first)
- [ ] Measure the three additions (`final_eval --rerun-reviews --multi --tables`), fill exp_019–021
- [ ] Label the stance sheet
- [ ] Tag the final commit
