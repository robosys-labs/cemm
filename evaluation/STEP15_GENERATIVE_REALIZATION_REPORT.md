# Step 15 — Generative Clause Realization and Familiar-Span Slot Bonus

Baseline: `7538c4d0` (Step 14). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`generate_clause`** (`templates.py`): generative realization by inverting taught template grammar via `Chart.generate`. Temporary span productions for the target tree's own surface leaves are added (per-token penalized weights) and retracted in `finally`; the top generated surface is returned, or `None` when no grammar covers the tree.
- **Predicate-hole rendering order:** extractive frame display (session object) → `Chart.generate` clause from native frame roles → role-join reconstruction → predicate name. Generative composition is now grammar-driven rather than ad-hoc string joining, and remains unconditional fallback.
- **Familiar-span slot bonus:** `Language.parse_template` accepts a `familiar` vocabulary (curriculum actions, chart words, encountered forms, template-store words — assembled in `AcquiredLanguageMemory.parse_template`); temporary span productions consisting entirely of familiar tokens get a 4× weight bonus. This is the recall-before-composition bias inside chart parsing itself, complementary to post-hoc slot priors.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step15_school_grammar_probe.json`, `evaluation/m7_step15_unified_only.json`, `evaluation/m7_step15_prose_holdout_unified.json`.

| Metric | Step 14 | Step 15 |
|---|---|---|
| Probe unified | 11/11 | **11/11** |
| SQuAD unified-only EM/F1 | 0.0133 / 0.0268 | **0.0167 / 0.0299** |
| MC160 unified-only EM/F1 | 0.0333 / 0.0541 | 0.0250 / 0.0543 |
| Unified story holdout | 20/160, overall 17.5%, foil_supported 0 | 20/160, overall 17.5%, foil_supported 0 (2 unified rows) |

Small SQuAD unified-only gain; MC160 mixed (EM down, F1 flat); story unchanged. Generative realization is unit-verified on taught frames (`pika va mova sok` surface regenerated from meaning) and does not regress calibration.

## Verification

Gate: `checks` **360 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (generation/familiarity only active on unified/template paths; `generate_clause` is only called from predicate-hole rendering in `execute_template`).

## Next

1. Familiar-span preference inside chart packing limits (beam retention by familiarity, not only weight).
2. Expand seed coverage for embedded clauses/nominal wh-heads to raise unified-only parse quality (not just rate).
3. Unified-only approaching legacy frontier structural F1 (0.0983) is the promotion bar before any default-switch discussion.
