# Step 21 — Chart `_fill` Optimization (Semantics-Preserving)

Baseline: `ddc5cbd2` (Step 20). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Diagnosis

Unified-only evaluation over 540 items took >10 minutes wall-clock, prompting a cProfile run (20 SQuAD-dev items, 67s under profiler):

- `Chart.parse` cumulative 41s of 68s; `advance` 1.8M calls; recursive `_fill` 9.9M calls (23.5s cumulative incl. generator overhead) — template instantiation per completed rule application dominates.
- `Situation.__init__`/`_seed_lexical_priors` 23.5s across 60 view constructions (one-time lexical seed cost amortized over full runs; not unified-specific).
- The Step 18 `prefer` tree-walk hook (already reverted) is not present in this profile.

## Change

`chart._fill` rewritten with an explicit loop and inlined slot checks (`type(...) is str` + prefix/digit test instead of per-node `_slot()` calls and generator recursion). Semantics identical: tuples recurse, `$<int>` leaves substitute, everything else passes through. No other chart behavior changed.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step21_school_grammar_probe.json`, `evaluation/m7_step21_unified_only.json`.

| Metric | Step 20 | Step 21 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0238 | 0.0133 / 0.0238 (identical) |
| MC160 unified-only EM/F1 | 0.0333 / 0.0566 | 0.0333 / 0.0566 (identical) |

Identical metrics confirm semantics preservation. Subset timing (20 items, no profiler): 18.6s with the optimized `_fill`. Full unified-only evaluation still takes ~10 minutes for 540 items — induced-grammar chart breadth (advance/consume over ~800 Q productions plus temporary spans) and legacy Situation seeding dominate the remainder; further optimization should target derivation count (rule indexing/pruning), not per-call overhead.

## Verification

Gate: `checks` **363 OK**, `tests` **283 OK**, `acceptance` **58 OK** (includes chat suite exercising chart paths).

## Next

1. Derivation pruning: index induced Q productions by first-symbol/wh-form (already left-corner indexed) and cap object-wh aux combinations by measured parse contribution.
2. Cache `_seed_lexical_priors` work across Situation constructions sharing one language object.
3. Unified-only quality: typed slot priors at parse time via cheap predictors only.
