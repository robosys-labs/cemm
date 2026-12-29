# Step 12 — Slot-Type Priors from Participations

Baseline: `ca5f3efc` (Step 11). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`learn_role_priors`** (`templates.py`): aggregates entity types actually observed in each `(predicate, role)` of materialized unified frames and teaches each new pair once per unified view via the kernel's existing `teach_role` mechanism (source `unified-participation`, tracked on the view to avoid recounting).
- **Entity-type sync:** unified ingest copies legacy entity types by display surface into unified entities before learning priors (bridge entities are created by surface and otherwise typeless).
- **`tree_role_score`:** graded slot-typing score for template trees — known-operator bonus plus `role_compatibility` for grounded role fillers (neutral 0.5 when no prior exists, 0.25 for unresolvable surfaces). Used as the final tiebreak in best-of-trees selection in unified `comprehend` and `unified_only_eval` (after status rank and coverage tier).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step12_unified_only.json`, `evaluation/m7_step12_school_grammar_probe.json`.

| Metric | Step 11 | Step 12 |
|---|---|---|
| Probe unified | 11/11 | **11/11** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0268 | 0.0133 / 0.0268 (unchanged) |
| MC160 unified-only EM/F1 | 0.0333 / 0.0541 | 0.0333 / 0.0541 (unchanged) |

Priors are learned and unit-verified (`water/actor` person prior beats plant-as-actor scoring), but they do not change dev selection: coverage tiers of competing parses rarely tie exactly, so the prior tiebreak seldom fires. Honest negative for end-to-end gain in this slice.

## Verification

Gate: `checks` **358 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (priors live only on unified views).

## Next

1. Use slot priors **inside parse ranking** (chart parse selection / tree execution filtering), not only as final tiebreak — e.g. prune induced parses whose grounded actor slot resolves to a type-incompatible entity when a compatible parse exists.
2. Predicate-slot typing: operator-known bonus already in score; extend to sense posteriors (`k.lexicon`) for novel predicates.
3. Re-measure unified-only F1 after parse-level prior filtering.
