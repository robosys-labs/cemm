# Step 33 — Owned Dependent Port Expansion

Baseline: `4d0caa60` (Step 32). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Motivation

The Step 32 failure trace found that answers frequently live on dependent role paths of the requested port (`attribute/modifier`, `descriptor_possessor`, `location/landmark`) while queries open only the base port.

## What changed

- `frontier.dependent_port_variants(view, fp, cfg)`: for a request opening port `P`, every witnessed dependent subpath `P/<dep>` on a claim with an owner value at `P` yields a rival plan that
  - keeps the owner as a hard role at `P` (the dependent is never flattened to its head), and
  - opens `P/<dep>` as the exact answer slot.
  Bounded to 4 variants per plan; generated alongside each Compiler frontier plan in `_compiler_frontier_plans` and deduplicated by plan signature.
- Unit test (`checks/test_unified_templates.py::test_dependent_port_variants_retain_owner`).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step33_school_grammar_probe.json`, `evaluation/m7_step33_unified_only.json`.

| Metric | Step 30 | Step 33 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0167 / 0.0295 | 0.0167 / 0.0295 (unchanged) |
| MC160 unified-only EM/F1 | 0.0292 / 0.0668 | **0.0333 / 0.0737** |

MC160 improves (dependent-port answers recovered); SQuAD unchanged because its dependent-role cases are sparser in the sampled winners.

## Verification

Gate: `checks` **384 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

Copular frame seed lesson (`X is Y` with attribute role) so object-wh induction can hole the described property instead of the bearer (traced Tesla case: all offered parses bind `actor`=`Father` while gold `priest` sits at `item`/`value`).
