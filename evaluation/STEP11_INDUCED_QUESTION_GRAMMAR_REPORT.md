# Step 11 — Induced Question Grammar from Taught Statements

Baseline: `a10e645b` (Step 10). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`induce_question_grammar`** (`cemm_sapiens/templates.py`): derives `goal='Q'` productions mechanically from taught `goal='T'` frame productions in the same chart store:
  - subject extraction: actor slot replaced by a curriculum interrogative form at the same position;
  - object extraction: interrogative + auxiliary fronted, item slot removed (slot indices remapped);
  - polar: auxiliary fronted over the full proposition, wrapped in `t:query` polar.
  Wh/aux inventories come from language data (`lexicon.requests` single-token forms, aux-tagged forms sorted by length, capped at 6). Induced rules carry source `induced:question-grammar` and are retracted together with the school-grammar source. No English word lists in code.
- **Best-of-trees selection** in unified `comprehend` and the unified-only evaluator: all parsed Q trees execute; selection prefers `supported`, then hypothesis, then coverage tier `(violated, -satisfied, unknown)` — replacing first-value arrival order.
- Facade `_apply_school_grammar` runs induction after teaching seed examples.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step11_school_grammar_probe.json`, `evaluation/m7_step11_unified_only.json`.

| Metric | Step 10 | Step 11 |
|---|---|---|
| Frozen probe unified | 11/11 | **11/11** (legacy 8/11) |
| SQuAD-dev unified-only parse | 50/300 (16.67%) | **214/300 (71.33%)** |
| SQuAD-dev unified-only EM/F1 | 0.0100 / 0.0153 | 0.0133 / 0.0268 |
| MC160 unified-only parse | 91/240 (37.92%) | **219/240 (91.25%)** |
| MC160 unified-only EM/F1 | 0.0167 / 0.0238 | 0.0333 / 0.0541 |

Honest interpretation: induction solves **parse coverage** (slot-position productions parse nearly any simple question shape), but execution quality on real prose remains the bottleneck — loose all-slot productions over-generate wrong role assignments, and first-pass ranking by soft coverage cannot reliably pick the intended reading (unified-only F1 ≈ 0.03–0.05 vs legacy frontier structural 0.0983). Slot-type priors (`role_constraints` learned from taught participations) and lexical restrictions on slot spans are the next mechanism needed before induced parses become accurate interpretations.

## Verification

Gate: `checks` **357 OK**, `tests` **283 OK**, `acceptance` **58 OK** (new induction unit test: subject/object/polar parses from one taught statement). Default path untouched (induction runs only inside opt-in school-grammar application).

## Next

1. Slot-type priors: learn `(predicate, role)` type expectations from taught/bridged participations (`teach_role`/`role_compatibility`) and use them to rank induced parses (actor slots prefer person-typed spans, predicate slots prefer operator-known spans).
2. Re-measure unified-only F1 after prior-ranked selection; then story unified measurement with seed + induction.
