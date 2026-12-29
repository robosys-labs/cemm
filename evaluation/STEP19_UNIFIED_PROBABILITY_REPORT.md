# Step 19 — Unified Probability Thread (Parse → Materialize → Execute → Select)

Baseline: `783cd02f` (Step 18). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

One factor-mass semantics now runs through learning, reading, execution, and questioning:

1. **Parsing:** `Language.parse_template_scored` returns `(tree, score, sources)` ranked by chart score with specificity tiebreak (same order as `parse_template`). `AcquiredLanguageMemory.parse_template_scored` supplies the familiar vocabulary.
2. **Reading:** unified ingest softmaxes competing parse scores of a clause into a posterior used as materialization `confidence` on frames/fluents/transitions/windows (`add_frame`/`add_state` confidence), so parse uncertainty is stored in the kernel once instead of being re-derived or discarded.
3. **Execution:** `execute_template` publishes best-row kernel mass on `Decision.probabilities` (hypothesis, polar, and certified paths). Row mass already multiplies kernel latent factors (mentions, senses, worlds, confidences) in `logic.py` — no new scoring code.
4. **Questioning:** best-of-trees selection in unified `comprehend` and `unified_only_eval` combines tree posterior × execution mass after the logical gates: `(supported, incompatible, hypothesis, coverage tier, -(tree_weight × mass), -role_score)`. Coverage tiers remain the logical gate above probability (contradictions demote below unknowns regardless of mass, per AGENTS).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step19_school_grammar_probe.json`, `evaluation/m7_step19_unified_only.json`.

| Metric | Step 18 | Step 19 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0167 / 0.0271 | 0.0133 / 0.0238 |
| MC160 unified-only EM/F1 | 0.0292 / 0.0547 | 0.0333 / **0.0594** |

Mixed small deltas: MC160 improves, SQuAD slips slightly. The thread is unit-verified end-to-end (parse posterior in frame confidences; execution mass on Decisions; selection keying), but probability product alone does not fix loose-parse role assignment errors, which dominate unified-only mistakes.

## Verification

Gate: `checks` **362 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (confidence threading is unified-ingest only; `Decision.probabilities` defaults preserve legacy semantics).

## Next

1. Use parse posteriors inside bridge/template competition during reading (soften frames by posterior instead of winner-take-all materialization where parses conflict).
2. Slot-filling familiarity inside chart packing via cheap predictors only (per-token penalties already do most work; tree-walk hooks measured harmful).
3. Unified-only quality: role-assignment accuracy from induced parses remains the bottleneck — typed slot priors at parse time, then re-measure.
