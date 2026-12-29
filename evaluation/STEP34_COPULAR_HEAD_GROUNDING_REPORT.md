# Step 34 — Copular Question Forms and Head-Suffix Grounding

Baseline: `f9e36b1f` (Step 33). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Traced failure

`What was the occupation of Tesla's father?` gold `priest`/`Serbian Orthodox priest`: gold was at the ceiling (`M_gold_port`/`M_op_match` true) but every offered template parse bound the hole to `actor` (`Father`) because no copular question construction existed and the modified nominal did not ground.

## What changed

- **Copular seed lessons** (`curricula/school_grammar.json`, data only): `Lena is happy.` / `Lena was happy.` frame statements and `What is Lena?` / `What was Lena?` question templates with the complement as the `item` hole.
- **Head-suffix grounding backoff** (`templates.resolve_entity`): after exact name and unique display match fail, the longest suffix of a modified nominal that resolves uniquely denotes the head referent (`the occupation of Tesla's father` → `Father`). The full phrase remains in the original template, so the restriction is never silently flattened away.

Traced result: the top parse now returns `serbian orthodox priest` for that question (previously `Father`).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step34_school_grammar_probe.json`, `evaluation/m7_step34_unified_only.json`.

| Metric | Step 33 | Step 34 |
|---|---|---|
| Probe unified | 15/15 | **15/15** |
| SQuAD unified-only EM/F1 | 0.0167 / 0.0295 | **0.0200 / 0.0365** |
| MC160 unified-only EM/F1 | 0.0333 / 0.0737 | 0.0333 / 0.0715 |

SQuAD improves (+0.007 F1); MC160 trades a little F1 at the same EM. Both remain far below the legacy structural bar (0.0983) and the 0.62 gate.

## Verification

Gate: `checks` **422 OK**, `tests` **283 OK**, `acceptance` **58 OK** (includes the externally added `cemm_neon` suite, verified this step: 37 neon tests OK).

## Next

1. Nominal wh-head coverage (`what nationality`, `other than X`) for the remaining no-proposal failures.
2. Grounding of unrepresented gold values (`drainage channels`, `Newton's Third`, `20th Century`).
3. Continue toward unified-only parity with the legacy structural channel before any default switch; locked holdout untouched.
