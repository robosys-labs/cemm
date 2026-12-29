# Step 22 — Defect Repair from the Implementation Review

Baseline: `9200058c` (Step 21). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

A line-by-line review of Steps 4–21 confirmed six defects in the opt-in unified code. This step fixes all six with regression tests.

## Fixed defects

1. **Negated fluent lowering** (`_Lowerer._fluent`): previously emitted both `('state',…)` and `('not',('state',…))` for open fluents (an impossible conjunction) and silently dropped `sign=-1` for grounded fluents (positive soft term). Now a negative fluent lowers to exactly one `not state` term; positive fluents keep their window/soft forms. Interval bounds are intentionally not projected onto the negative channel (documented).
2. **Unselected transition endpoints** (`_Lowerer._trans`): both `boundary_state` endpoints were always hard, so an unknown `from` hole blocked the answerable `to` question. Selected/grounded endpoints are hard; unselected hole endpoints are omitted; if neither endpoint is live the bearer's state remains addressable.
3. **Unselected role holes** (`_Lowerer._frame`): secondary holes now lower to soft `frame_role` (referential terms are soft per AGENTS) instead of hard exact joins that can empty the plan.
4. **Causal-kind honesty** (`materialize` EDGE): an unknown or hole kind previously became `purpose`. Now no `CausalLink` is fabricated; the unresolved kind is reported in the materialization result.
5. **`merge_templates` conflicts**: two distinct holes are no longer unified, and conflicting descriptors for the same `(kind, port)` reject the merge (parses stay separate worlds).
6. **Template grammar persistence**: `AcquiredLanguageMemory.export/load` now carry `template_rules`, `template_lessons`, and a separate `template_fingerprint` (verified only when present, so older checkpoints remain loadable). `Language.rules_export/rules_load` round-trip exact source-weighted chart memory.
7. **Polar refutation** (`execute_template`): when every constructed row is refuted, the result is `contradicted False` (with the refuting coverage) instead of `unknown`; clean witness → True, unknown-bearing witness → True hypothesis, no rows → unknown (C15).

## Measured results (U5 guard)

- Frozen probe: unified **15/15** (legacy 10/15).
- Unified-only receipts unchanged: SQuAD parse 231/300, EM 0.0133, F1 0.0238; MC160 parse 221/240, EM 0.0333, F1 0.0566. The fixes concern edge cases (negation, unselected holes, kind honesty, merge conflicts, checkpointing, polar negatives) that the standard eval items rarely exercise; no regression either.

## Verification

Gate: `checks` **370 OK**, `tests` **283 OK**, `acceptance` **58 OK** (7 new defect-regression tests).

## Remaining plan items

Multi-hole strict certification (secondary holes), unified fourway `question` mode, broader English Q-seed coverage, runtime pruning, and the legacy plan gates (M3 ≥0.20, M5 >0.62, M6 story >60%, M7 summarization, M8 locked holdout blocked).
