# Step 18 — Familiarity-Aware Packing (Tried, Reverted) and Descriptor Demotion

Baseline: `57e1eeda` (Step 17). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed (net)

- **Chart `prefer` hook retained but unused by default:** `Chart.parse(..., prefer=None)` adds an optional bonus used only for beam retention/final ordering. `Language.parse_template` tried a familiarity `prefer` callback (walk meaning leaves per pack operation) — it slowed unified-only evaluation ~5× (96 CPU-minutes, killed) with no gain, because temporary-span familiarity weights (Step 15, 4×) already bias chart scores. The hook remains as a cheap-predictor extension point; `parse_template` no longer passes it.
- **Beam limit restored to 8** in unified ingest/comprehend/evaluator (limit 16 from Step 17 gained no parses and multiplied cost with induced productions).
- **Session-surface fallback in `resolve_entity`:** a unique kernel entity displaying exactly the surface resolves even without name registration.
- **Which-head descriptor demotion** is unit-verified: a `person`-restricted actor query rejects a `boy`-descriptor frame (violated) in favour of an unknown-descriptor actor (unknown), via existing three-valued soft domain semantics.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step18_school_grammar_probe.json`, `evaluation/m7_step18_unified_only.json`.

| Metric | Step 17 | Step 18 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only parse / EM / F1 | 231/300, 0.0200 / 0.0315 | 231/300, 0.0167 / 0.0271 |
| MC160 unified-only parse / EM / F1 | 221/240, 0.0250 / 0.0510 | 221/240, **0.0292 / 0.0547** |

Mixed small deltas (beam 16→8 trades a little SQuAD quality for ~5× speed). Runtime note: unified-only evaluation over 540 items takes ~10 minutes wall-clock with induced grammar at limit 8; progress prints every 50 items (`squad_dev300: n/300`).

## Verification

Gate: `checks` **361 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next (Step 19)

Unified probability thread: parse posteriors → materialization confidence → kernel latent factors → execution row mass → tree×mass question selection, with coverage tiers remaining the logical gate above probability.
