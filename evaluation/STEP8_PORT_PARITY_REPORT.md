# Step 8 — Quantity-Surface Parity, Generic Plan-Bridge Rescue, Clause Rendering

Baseline: `844b262f` (Step 7). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **Quantity surfaces preserved in bridge:** numeric port gaps traced to legacy frame `quantities` carrying original amount surfaces (`5 million`, `three`, `17`) while bridge derived quantities only from scalar entities (`5000000`). `templates_from_claims` now copies legacy frame quantities verbatim per claim uid (scalar fallback retained).
- **Generic plan-bridge rescue:** the topology restriction on Compiler-plan→template conversion in unified `comprehend` is lifted (generic single-event frame templates now eligible), still under rescue-only precedence (supported returns immediately; uncertified unified candidates never displace legacy graded values).
- **Predicate-hole clause rendering:** when a hole binds a frame predicate, rendering reconstructs clause text from native frame roles (actor, predicate, item/to/location/origin/result/value) when `view.display(frame)` is unavailable on the unified kernel.

## Measured results (U5 guard, frozen lexical language)

Harness receipt: `evaluation/m7_step8_hconstructed_dev.json`.

| Metric | Legacy | Unified Step 7 | Unified Step 8 |
|---|---|---|---|
| `M_gold_any` | 118/300 (39.33%) | 118/300 | **118/300 (39.33%)** |
| `M_gold_port` | 69/300 (23.0%) | 61/300 (20.33%) | **69/300 (23.0%)** |
| `M_op_match` | 31/300 (10.33%) | 26/300 (8.67%) | **30/300 (10.0%)** |
| fourway unified scene dev/holdout | 60/0 legacy scene | 60/60 | **60/60** |

Unified story measurement (`evaluation/run_unified_story.py`, receipts `m7_step8_prose_*_unified.json`):

| Fixture | Answerable | Overall | cause | state | foil_supported | unified rows |
|---|---|---|---|---|---|---|
| prose_dev | 9/48 (18.75%) | 18.33% | 0.0 | 0.0 | 0 | 1 |
| prose_holdout | **22/160 (13.75%)** | **18.0%** | 0.025 | **0.025** | 0 | 6 |

vs Step 7 unified holdout (20/160, state 0.0): +2 answerable, state skill first nonzero. Default (`unified=False`) path unchanged by construction (bridge/plan-bridge/rendering changes are unified-only).

## Verification

Gate: `checks` **355 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Starter `goal='Q'` grammar induced from reading repairs so unified question parsing fires without Compiler plan conversion; measure unified-only SQuAD-dev/MC160.
2. Close remaining `M_op_match` gap (30 vs 31 negligible) and raise absolute coverage via passage construction (multiword boundaries, episode/time inheritance) targeting spec C9 floors.
3. Clause-level cause/state semantic matching against fixture gold beyond exact normalization.
