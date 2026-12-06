# Abstract vs results inconsistency (Gold)

## Real corpus scan (rule detector)

- 1024 structured papers; 428 have claim numbers in their abstract (1375 numbers in 823 sentences).
- Found in the results part (rounding / percent tolerated): 853 of 1375 (62.0%).
- Flagged: 328 sentences in 184 papers. A flag means 'not found in the parsed text', not 'false': tables are not parsed (images), and some abstract numbers are computed from the body (a gain = the difference of two table cells).
- Human check: `labels/inconsistency/sheet_human.csv`, 40 flagged sentences, label column empty, categories: real inconsistency | number only in a table not parsed | computed from body numbers | parsing error | other. Filled so far: none.

## Constructed perturbations (labels by construction)

Same abstract sentences in three versions (original, one number changed, one comparison word flipped); evidence = 5 results sentences chosen with the original sentence (closest ones, or anchored on its numbers first).

| Detector | Original flagged (false alarm) | Number changed: detected | Direction flipped: detected | Balanced accuracy | Precision |
| --- | --- | --- | --- | --- | --- |
| rule | 0/150 | 148/150 | 0/150 | 0.747 | 1.0 |
| MiniCheck, closest evidence | 106/150 | 150/150 | 145/150 | 0.638 | 0.736 |
| rule or MiniCheck (closest) | 106/150 | 150/150 | 145/150 | 0.638 | 0.736 |
| MiniCheck, anchored evidence | 97/150 | 150/150 | 144/150 | 0.667 | 0.752 |
| rule or MiniCheck (anchored) | 97/150 | 150/150 | 144/150 | 0.667 | 0.752 |
| MiniCheck, anchored + claim clauses | 97/150 | 150/150 | 143/150 | 0.665 | 0.751 |
| rule or MiniCheck (anchored + clauses) | 97/150 | 150/150 | 143/150 | 0.665 | 0.751 |

Variants: 'closest evidence' was the first design; 'anchored' and 'claim clauses' were added after it flagged most correct sentences, and are measured on the same frozen items (no item was changed to fit them).

Reading: the rule detector cannot see a flipped direction by design (no number changes); MiniCheck is the semantic check. The original sentences are consistent by selection for the rule (their numbers were found), so the rule's false alarm on them is 0 by construction, and a changed number is absent from the paper by construction: the rule's two scores here only check the code; its real false alarm rate is what the human sheet measures.
