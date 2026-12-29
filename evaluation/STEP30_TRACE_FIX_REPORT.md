# Step 30 — Trace and Fix: Directional Guard, Polar Grounding, Transition Agreement, Truncation Honesty

Baseline: `b14fdfc4` (Step 29). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Fixes

1. **Directional marker guard** (`binding.orient`): the Step 28 temporal-adjunct guard could swallow a directional particle before a numeral (`moved up 3`). Markers tagged `direction` now keep their particle role; `in 2011` still stays a time relation.
2. **Polar propositions are fully grounded** (`frontier.compiler_request_plan`): in a polar question every participant is part of the proposition tested, so role terms stay hard (kernel `conditional_factors` doctrine); uniquely resolvable `label_role` restrictions are promoted to hard participants, while ambiguous ones stay soft and empty proper domains are blocked separately. This removes the unsound case where a denied event involving other constants could refute a grounded polar proposition.
3. **Transition hole agreement** (`templates.tree_proposal_agreement`): `t:trans` endpoint holes now agree with `value`/`attribute` request ports instead of the unmapped `to` port.
4. **Truncation honesty in unified execution** (`templates.execute_template`): truncated rows were silently dropped and could still certify. Now truncation is recorded (`Decision.truncated`, `'incomplete exploration'` in `missing`) and blocks strict certification; non-truncated results are unchanged by construction. Unknown-port diagnostics now name the role port consistently (`term[3]` for role/frame_role).

## Verification (U5 guard)

- Targeted suites: 34 + 26 unified/binding/regression tests OK.
- Frozen probe: unified **15/15** (legacy 10/15).
- Legacy panels vs Step 27 baseline: sealed 40, blind 40, fables 17/13, fresh 50, fresh2 39, neutral 158/30 — **0 row diffs** on all six.
- Unified-only receipt (`evaluation/m7_step30_unified_only.json`, generated before the truncation-only change): SQuAD parse 231/300, EM 0.0167, F1 0.0295; MC160 parse 219/240, EM 0.0292, F1 0.0668.
- Gate: `checks` **383 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Remaining

- Unified-only F1 remains far below the legacy structural bar (0.0983) and the 0.62 gate.
- Multilingual construction coverage, runtime pruning of the induced chart, and locked-holdout evaluation (blocked until dev gates pass).
