# Step 29 — Multi-Hole Graded Validation and Remaining Unified Defect Repairs

Baseline: `0b1f4778` (Step 28). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Defects fixed (confirmed by the post-Step-28 review)

1. **`_identity_stable` stopped at the first hole-bearing role** (`frontier.py`): it returned `True` on the first role without an identity domain and never checked later holes. It now checks every hole role and returns `False` if any domain is not led by the selected value.
2. **Multi-hole certification was unsound** (`_certify_strict`): only `?answer` was stability-checked. New `_multi_hole_stable` requires every selected hole to be uniquely bound among the clean explanation records of the certified value; otherwise certification is withheld (graded answers still returned).
3. **`materialize` rejected a `t:query` envelope**: query trees now unwrap to their inner template (symmetric with `execute_template`).
4. **Shade descriptors omitted their target** (`_Lowerer._frame`): a shade now also emits `shade_target` for the described port's grounded bearer, matching the candidate path.

## Multi-hole graded validation (next plan item)

- New `Decision.hole_bindings` field: for every selected hole actually bound on the winning row, `(hole_name, value)` is surfaced; unbound holes remain explicit in `missing` rather than blocking the row or being silently discarded.
- `lower_query` selects only **hard-bound** holes. Soft-only holes still participate as probes and appear in row bindings when satisfied, but an unbound select no longer makes native execution reject the whole row.
2. **Only the primary hole is an exact slot** (`_Lowerer._frame`): secondary requested holes lower to soft `frame_role` terms (C5), so partial multi-hole answers survive.

Test: `checks/test_unified_templates.py` (`multi_hole_partial_answer_surfaces_validated_holes`, `multi_hole_certification_requires_stable_holes`) on an isolated kernel.

## Measured (U5 guard)

Receipts: `evaluation/m7_step29_school_grammar_probe.json`, `evaluation/m7_step29_unified_only.json`.

| Metric | Step 28 | Step 29 |
|---|---|---|
| Probe unified | 15/15 | **15/15** (legacy 10/15) |
| SQuAD unified-only EM/F1 | 0.0200 / 0.0329 | 0.0167 / 0.0295 |
| MC160 unified-only EM/F1 | 0.0292 / 0.0668 | 0.0292 / 0.0668 |

Small SQuAD dip as secondary holes stop being hard constraints (fewer rows rejected, different winners); MC160 unchanged. No strict regression: multi-hole certification is now stricter, single-hole unchanged.

## Verification

Gate: `checks` **382 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Real-prose construction coverage (`M_gold_port`/`M_op_match` floors) and multiword proper/particle boundaries through language data.
2. Runtime pruning of the induced chart (derivation counts remain the cost driver).
3. Unified-only quality remains far below legacy structural F1 (0.0983) and the 0.62 gate; locked holdout untouched.
