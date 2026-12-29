# Step 23 — Closed-Class Rule Guard, Transition-Fluent Interval Repair, Topology Preference

Baseline: `83e89742` (Step 22). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`Chart.parse(..., rule_filter=None)`**: an optional rule filter applied during chart consumption/unary closure without mutating learned rules. `Language.parse_template` passes a filter when a closed-class predicate is supplied: **unary lexical rules for closed-class forms are never slot fillers** (a `did`/`what`/`to` terminal cannot fill a predicate or role slot). Multi-symbol constructions containing function words are unaffected (e.g. `the Amazon`, `carry to Tomas` remain valid spans). Tag-free languages declare no closed class, so their grammar is unrestricted.
  - Root cause found during review: contrast induction can create a unary lexical rule mapping a closed form to a content meaning, which the chart then used as a predicate (`What did Mina carry to Tomas?` → predicate `did`). An earlier attempt to restrict spans containing function words was measured harmful (parse rate 77%→3.7%) and reverted; the rule-level guard targets only the defective path.
  - Also fixed a local-variable shadowing bug (`closed` parameter overwritten by the edge-punctuation set).
- **Transition-fluent interval repair in unified ingest**: ingest is now two-pass — collect every chart/bridge template for the document, derive transition keys `(relation, bearer)`, then materialize, skipping standalone fluents superseded by a transition. Previously the chart-parsed `was blue` fluent stayed open (`start=1,end=None`) alongside the `became red` transition, so both endpoints were active and a to-value question could answer the before-value. Now the before-value is represented only by the transition's closed interval.
- **Question-local topology preference**: when the grammar offers a transition (`t:trans`) reading for a question, rival frame readings are demoted at equal coverage (in unified `comprehend` and the probe). No blind richness bonus: preference applies only among parses of the same question.
- `tree_topology(tree)` helper (query envelope unwrapped).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step23_school_grammar_probe.json`, `evaluation/m7_step23_unified_only.json`.

| Metric | Step 22 | Step 23 |
|---|---|---|
| Probe unified | 15/15 | **15/15** (legacy 10/15) |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0238 | **0.0200 / 0.0329** |
| MC160 unified-only EM/F1 | 0.0333 / 0.0566 | 0.0292 / **0.0660** |

## Verification

Gate: `checks` **371 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Multi-hole strict certification (secondary holes in `_certify_strict`/`covers_frontier_question`).
2. Unified fourway `question` mode measurement.
3. Broader seed coverage and runtime pruning; unified-only F1 still far below legacy structural 0.0983 and the 0.62 gate.
