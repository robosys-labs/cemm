# Step 14 — Meaning-Based Extractive Realization (Not Substring Ranking)

Baseline: `348cd6f8` (Step 13). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Correction applied

The first Step 14 attempt ranked answers by surface-substring match to source text. That was the wrong layer: random passage spans are extractive-looking regardless of meaning, and it measurably degraded calibration (unified story holdout overall 18.0% → 12.0%, foil pass collapsing as loose induced parses rescued wrong values on foils). It was reverted and reframed:

**Meaning → extractive first, generative fallback.** An answer is extractive when its bound primary value *is* a native session object (entity/frame already in the kernel from reading), realized with its familiar session surface. Generative answers are compositions at query time (computed scalars, predicate names, clause reconstructions joining roles). This mirrors recall-before-composition: familiar native objects from the reading session are preferred at equal coverage; composition is unconditional fallback, never blocked.

## What changed

- `realization_kind(view, row, rendered)` in `templates.py`: `'extractive'` iff the primary bound value (`?answer`) is a session frame id present in `k.frames`, or a session entity id in `k.entities` (tuples: all entities session-bound); otherwise `'generative'`. `is_extractive` kept as the boolean wrapper.
- `execute_template` ranking inserts realization kind after coverage tier and before mass: `(violations, -satisfied, unknown, generative?, -mass, value)`.
- Unified ingest records `_source_texts` on the unified view (session surfaces) — used only for span diagnostics, not ranking.
- **Clean-coverage rescue gate** (retained from the corrected Step 14 attempt): uncertified unified candidates (direct or plan-bridge) rescue legacy abstentions only when every soft term is satisfied (empty coverage counts clean). Supported unified results still return immediately. This restored foil calibration after induced-parse rescues regressed it.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step14_unified_only.json`, `evaluation/m7_step14_school_grammar_probe.json`, `evaluation/m7_step14_prose_holdout_unified.json`.

| Metric | Step 13 | Step 14 |
|---|---|---|
| Probe unified | 11/11 | **11/11** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0268 | 0.0133 / 0.0268 (unchanged) |
| MC160 unified-only EM/F1 | 0.0333 / 0.0541 | 0.0333 / 0.0541 (unchanged) |
| Unified story holdout | 20/160, overall 17.5%, foil_supported 0 | **20/160, overall 17.5%, foil_supported 0** (2 unified rows) |

Meaning-based realization ties almost everywhere entity answers dominate (all session-bound), so dev metrics are unchanged — the value is architectural correctness (identity provenance, not string coincidence) and protection against generative compositions outranking grounded native objects at equal coverage. The earlier substring attempt's harm (foil collapse) is avoided by construction now: realization kind never promotes a candidate across coverage tiers or rescue gates.

## Verification

Gate: `checks` **359 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Generative realization via `Chart.generate` for clause answers (cause clauses) when no session frame surface exists, replacing role-join reconstruction.
2. Slot-filling by session familiarity inside parse ranking (known entity/operator spans preferred during chart parse, not only after execution).
3. Unified-only F1 remains the long pole: coverage tiers of loose induced parses still dominate selection errors.
