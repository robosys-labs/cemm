# Step 24 — Unified Fourway Question Mode (Promotion Gate Evidence)

Baseline: `e4fe33ad` (Step 23). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- `evaluation/hconstructed.py` now measures the unified **question** mode of the fourway decomposition: gold passage frames are supplied as native templates (`t:frame(gold_op, gold_roles)`), the raw question is parsed by the unified seeded+induced grammar (`goal='Q'`), and executed on the unified kernel. This mirrors fourway's `question` mode (given passage facts + raw question) but through the unified template path instead of the legacy inverse `Compiler`.

## Measured results (U5 guard)

| Mode | Dev 60 | Holdout 60 |
|---|---|---|
| legacy `given` (gold passage frames + gold query) | 60/60 | 60/60 |
| legacy `scene` (raw passage + gold query) | 60/60 | **0/60** |
| legacy `question` (gold passage frames + raw question) | 58/60 | **20/60** |
| unified `scene` (raw passage + gold template) | 60/60 | 60/60 |
| **unified `question` (gold passage frames + raw question)** | **60/60** | **60/60** |

The unified question-construction path handles every holdout paraphrase (shift/transport/hand/spot families) at 60/60, where the legacy inverse grammar reaches only 20/60 with the same gold passage facts. Combined with unified `scene` 60/60 on holdout, this is the first decomposition where one representation and one constructor cover both passage and question sides of the held-out template families.

Honest caveats: the fourway episodes are generated template families, the seed grammar is authored, and gold passage frames are supplied programmatically. This is a decomposition measurement of construction capability, not external benchmark accuracy; SQuAD unified-only F1 (0.0329) remains far below the legacy structural bar (0.0983) and the 0.62 gate because real prose is far outside the seed's construction coverage.

## Verification

Gate: `checks` **371 OK**, `tests` **283 OK**, `acceptance` **58 OK**.

## Next

1. Multi-hole strict certification (secondary holes).
2. Broader construction coverage for real prose (embedded clauses, nominal wh-heads) measured by `M_gold_port`/`M_op_match` and unified-only F1.
3. Runtime pruning of the induced chart.
