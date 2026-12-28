# Step 5 — Starter Bridge, Compatible-Refinement Union, and H_constructed Baseline

Baseline: `35019e1d` (Step 4). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **`templates_from_claims` starter bridge** (`cemm_sapiens/templates.py`): committed legacy claims → native templates per record.
  - Subset completeness variants collapse to the maximal claim (fixes duplicate `water` frames: `r1:0:h0`/`h1` → one `intended` frame with `time`).
  - `become` claims → `t:trans` with prior fluent value searched by raw actor id (before-interval closed at materialization); resultative duplicate predicate claims dropped; `be`+`state` duplicates deduped to one fluent.
  - All other claim roles preserved verbatim on frames (including shade/attribute/descriptor roles) with surface-display leaves (unified kernel owns its own entity ids); contextual claims skipped, never unwrapped.
- **`merge_templates` compatible-refinement union:** parses of one clause merge when bindings are pairwise compatible (non-hole wins); conflicting grounded values stay separate. `Sapiens(unified=True)` ingest now folds chart parses through the union and falls back to the bridge per record. `read_batch` also ingests unified templates.
- **View-persistent materialization counter:** frame identities no longer collide/overwrite within a record (bug found by the harness: only the last bridge frame per record survived).
- **`evaluation/hconstructed.py` frozen harness** (C9): per-item `M_gold_any` / `M_gold_port` / `M_op_match` over legacy and unified kernels, lexical-alignment-only ceiling component, and existing `fourway` decomposition as reference. Surface-based occurrence values include native descriptor/quantity surfaces.

## Measured baseline (SQuAD-dev 300, frozen lexical language, U5 guard)

Receipt: `evaluation/m7_step5_hconstructed_dev.json`.

| Metric | Legacy kernel | Unified (bridge) kernel |
|---|---|---|
| `M_gold_any` | 118/300 (39.33%) | 117/300 (39.0%) |
| `M_gold_port` | 69/300 (23.0%) | 57/300 (19.0%) |
| `M_op_match` | 31/300 (10.33%) | 21/300 (7.0%) |
| `has_proposal` | 258/300 (86%) | 258/300 (86%) |

Ceiling spike components: lexical-alignment-only EM **0.0467**, F1 **0.1722**. Universe-soft execution over existing claims is bounded by the Step 4 structural channel (F1 0.0983) and operator-match coverage above (10.33%): both are far below the 0.62 dev gate, confirming C12 — stop and revise mechanisms on dev; do not run locked holdout.

`fourway` reference (unchanged): dev `given/scene/question/both` = 60/60/58/58; holdout episodes = 60/0/20/56. The holdout `scene=0/60` failure is passage-side construction on unfamiliar templates, not ranking.

## Interpretation

The bridge achieves parity on gold-as-native-value coverage (`M_gold_any`) while remaining below legacy on port/operator match — descriptor-role ports and predicate scope/lemma differences account for the gap. This is the pre-registered baseline for the next milestone: unified passage construction must raise `M_gold_port`/`M_op_match` and fourway `scene` on dev/holdout episodes **before** question ranking improvements are credited.

## Verification

- Gate: `checks` **354 OK**, `tests` **283 OK**, `acceptance` **58 OK** (default `unified=False` path unchanged).
- New tests: starter bridge future-variant merge + transition endpoints, compatible-union conflict rejection (`checks/test_unified_templates.py`, 5 tests).

## Next

1. Unified passage construction improvements measured by this harness (multiword proper/particle boundaries via language data, lemma/operator bridging at construction time, episode/time inheritance) targeting `M_gold_port ≥ 2×` baseline and fourway holdout `scene ≥ 0.60`.
2. Story state/cause via `t:trans`/`t:edge` materialization on story fixtures.
3. LexicalSpace sense factors through `k.lexicon` for unseen verbs (Step 6).
