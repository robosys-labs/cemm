# Step 20 — Posterior-Softened Competing-Parse Materialization

Baseline: `f9294828` (Step 19). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

Unified ingest no longer discards conflicting parses. Compatible parses still fold through `merge_templates` into one frame at the top parse's posterior confidence; remaining conflicting parses with posterior ≥ 0.15 (at most 2 per clause) materialize as competing frames at their own posterior confidence. Execution then ranks them through the shared kernel factor-mass semantics (frame confidence enters observation weights), instead of an ingest-time winner-take-all choice.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step20_school_grammar_probe.json`, `evaluation/m7_step20_unified_only.json`.

| Metric | Step 19 | Step 20 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0238 | 0.0133 / 0.0238 (unchanged) |
| MC160 unified-only EM/F1 | 0.0333 / 0.0594 | 0.0333 / 0.0566 |

Honest negative-to-flat: softened alternatives do not measurably change dev selection (competing frames from junk segmentations carry low posteriors and rarely win; correct alternatives were already reachable via the merged top parse on most items). The mechanism is retained because it removes an information-destroying step (conflicting readings now persist as weighted hypotheses, consistent with AGENTS revise-don't-erase), at no measured cost beyond ingest time.

## Verification

Gate: `checks` **363 OK**, `tests` **283 OK**, `acceptance` **58 OK** (new soft-alternatives test included). Default path untouched.

## Next

1. Typed slot priors at parse time inside chart packing via cheap predictors only (per-token penalties already carry familiarity; tree-walk hooks measured harmful at Step 18).
2. Unified-only quality: role-assignment accuracy from induced parses remains the bottleneck vs legacy structural F1 0.0983.
3. Runtime: unified-only evaluation over 540 items takes ~10 minutes wall-clock; profile chart parse budgets before any default-switch discussion.
