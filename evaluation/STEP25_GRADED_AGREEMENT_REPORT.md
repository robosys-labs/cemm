# Step 25 — Graded Question Agreement (Maximum Validation, Not Certification)

Baseline: `91d7a8de` (Step 24).

Guiding principle (user direction): CEMM should not aim for strict or 100% certification but for the maximum possible validation when possible, as biological comprehension does. Strict proof remains only an admission boundary (AGENTS: continuous, defeasible understanding; strict certification at verified-answer/admission boundaries).

## What changed

- **`tree_proposal_agreement(view, tree, question)`** in `templates.py`: a graded 0..2 validation score comparing a parsed template with independently parsed curriculum question proposals:
  - operator agreement: template predicate (or its learned `operator_meanings` names) intersects the proposal operator, its curriculum equivalence group, or its canonical `semantic_operator`;
  - hole-port agreement: at least one hole-bearing role port is declared in `request_ports` for the proposal's requested kind (no holes ⇒ neutral port agreement).
  This is soft evidence for ranking only; it never certifies an answer.
- Inserted into unified best-of-trees selection (`facade.comprehend`, `unified_only_eval`) after coverage tier/topology and before probability mass.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step25_school_grammar_probe.json`, `evaluation/m7_step25_unified_only.json`.

| Metric | Step 24 | Step 25 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0200 / 0.0329 | 0.0200 / 0.0329 |
| MC160 unified-only EM/F1 | 0.0292 / 0.0660 | 0.0292 / **0.0668** |

Small MC160 gain; SQuAD unchanged. Agreement key rarely changes the winning tree because coverage tiers already separate most rivals, but it is the first selection signal that validates an interpretation against the question's own independently parsed proposal without demanding a certificate.

## Verification

Gate: `checks` **372 OK**, `tests` **283 OK**, `acceptance` **58 OK** (new agreement unit test: matching slot scores 2, disallowed hole port scores lower, never > 2).

## Next

1. Broader real-prose construction coverage (embedded clauses, nominal wh-heads) measured by `M_gold_port`/`M_op_match` and unified-only F1.
2. Graded validation for multi-hole answers: per-hole statuses surfaced as partial answers instead of withholding.
3. Runtime pruning of the induced chart.
