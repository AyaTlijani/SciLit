# Citation audit (Gold)

Research question: does sentence-by-sentence verification remove invented citations, and at what cost in coverage?

Computed from the saved runs (`data/eval_runs/`), nothing generated again. *Draft* = every sentence the synthesis wrote; *kept* = the sentences the verifier accepted (what the user sees). Quotes checked against the parsed PDFs: yes.

## References

| | plan + MiniCheck (test) | single call + MiniCheck (test) | plan + MiniCheck (held-out) | single call + MiniCheck (held-out) | template + DeBERTa (test, earlier reading) | template + DeBERTa (held-out, earlier reading) |
| --- | --- | --- | --- | --- | --- | --- |
| questions | 30 | 30 | 12 | 12 | 30 | 12 |
| reading-card claims drafted (stage 1) | 684 | 684 | 228 | 228 | 677 | 227 |
| reading-card claims verified (stage 1) | 596 | 597 | 193 | 193 | 556 | 187 |
| sentences drafted | 197 | 185 | 63 | 76 | 556 | 187 |
| sentences kept | 178 | 79 | 61 | 37 | 552 | 184 |
| citations drafted | 515 | 376 | 159 | 152 | 556 | 187 |
| citations kept | 462 | 158 | 153 | 68 | 552 | 184 |
| invented claim IDs (draft) | 0 | 0 | 0 | 0 | 0 | 0 |
| papers not retrieved (draft) | 0 | 0 | 0 | 0 | 0 | 0 |
| papers not in corpus (draft) | 0 | 0 | 0 | 0 | 0 | 0 |
| quotes not in the PDF (draft) | 0 | 0 | 0 | 0 | 0 | 0 |
| author names misattributed (draft) | 0 | 0 | 0 | 0 | 1 | 0 |
| unsupported sentences (draft) | 0.096 | 0.573 | 0.032 | 0.513 | 0.007 | 0.016 |
| refs existing + supporting (draft) | 0.904 | 0.427 | 0.968 | 0.487 | 0.993 | 0.984 |
| refs existing + supporting (kept, verifier's view) | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| verifier false acceptance (verifier test set) | 0.083 | 0.083 | 0.083 | 0.083 | 0.333 | 0.333 |
| verifier false rejection (verifier test set) | 0.156 | 0.156 | 0.156 | 0.156 | 0.438 | 0.438 |
| est. truly unsupported (draft) | — | 0.548 | — | 0.469 | — | — |
| est. truly unsupported (kept) | — | 0.106 | — | 0.080 | — | — |
| est. refs existing + supporting (kept) | — | 0.894 | — | 0.920 | — | — |
| decorative citations (draft) | 3 | 34 | 1 | 18 | 0 | 0 |
| decorative citations (kept) | 3 | 13 | 1 | 2 | 0 | 0 |
| misattribution candidates (draft) | 0 | 13 | 0 | 4 | 0 | 0 |
| misattribution candidates (kept) | 0 | 0 | 0 | 0 | 0 | 0 |
| candidates confirmed by MiniCheck | 0 | 1 | 0 | 0 | 0 | 0 |

## Coverage cost of verification

| | plan + MiniCheck (test) | single call + MiniCheck (test) | plan + MiniCheck (held-out) | single call + MiniCheck (held-out) | template + DeBERTa (test, earlier reading) | template + DeBERTa (held-out, earlier reading) |
| --- | --- | --- | --- | --- | --- | --- |
| verified claims available | 596 | 597 | 193 | 193 | 556 | 187 |
| claims cited (draft) | 515 | 227 | 159 | 93 | 556 | 187 |
| claims cited (kept) | 462 | 131 | 153 | 52 | 552 | 184 |
| claim coverage (draft) | 0.864 | 0.380 | 0.824 | 0.482 | 1.000 | 1.000 |
| claim coverage (kept) | 0.775 | 0.219 | 0.793 | 0.269 | 0.993 | 0.984 |
| claims lost by verification | 0.103 | 0.423 | 0.038 | 0.441 | 0.007 | 0.016 |
| papers with a verified claim | 200 | 200 | 69 | 69 | 196 | 69 |
| papers cited (kept) | 163 | 91 | 59 | 37 | 194 | 69 |
| paper coverage (kept) | 0.815 | 0.455 | 0.855 | 0.536 | 0.990 | 1.000 |
| papers lost by verification | 0.074 | 0.368 | 0.017 | 0.302 | 0.010 | 0.000 |
| words drafted | 4324 | 2596 | 1335 | 1065 | 12945 | 4384 |
| words kept | 3921 | 1012 | 1275 | 484 | 12861 | 4305 |
| words lost by verification | 0.093 | 0.610 | 0.045 | 0.546 | 0.006 | 0.018 |

Paired bootstrap over questions (10,000 resamples) on the share of verified claims cited by a kept sentence:

- final_test vs final_test_single: mean difference 0.524, p = 0.0
- final_heldout vs final_heldout_single: mean difference 0.503, p = 0.0

## Reading

- *Invented* references are impossible by construction at both levels: the reader cites sentence IDs and the single-call synthesis cites claim IDs through a JSON-schema enum, and the plan design fixes citations in code before any text exists. The audit confirms it on every drafted citation (row 'invented claim IDs'). The failure that remains is a REAL reference that does not support the sentence.
- Verification removes those sentences from what the user sees; what slips through is bounded by the verifier's false acceptance, estimated in the 'est.' rows from the verifier test set (ChatGPT labels, 56 test items: a wide interval). '—' = not identifiable: the run rejects fewer sentences than the verifier wrongly rejects on its test set, so those error rates do not describe this run.
- The cost is coverage: the share of verified claims and papers that no kept sentence cites any more. The single-call design pays it far more than the plan design (table above, bootstrap below it).
- Misattribution candidates are lexical (`reports/citation_audit_candidates.csv`, column `human_label` left empty for a human check); with `--minicheck` they are checked against the other paper's sources.
