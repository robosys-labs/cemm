# M0 baselines (2026-12-28, commit 081880d9 code)

Recorded before any Milestone 1+ behavior change. SQuAD-dev/MC160 receipts below were
produced with `--no-guard` (U5 `joint.npz` still reachable through legacy
`open_model.interpret` span scoring) and are therefore **contaminated baselines**,
kept only to measure the honest drop when Task 1.2 removes U5 from native reasoning.

## SQuAD-dev certified (300 questions, `baseline_m0_squad_dev.json`)

- EM 0.0200 (6/300), F1 0.0352
- `supported` count 22, of which 5 EM
- read errors: 5 items (passage `read()` raised; counted as misses)

## MC160 open-answer certified (240 questions, `baseline_m0_mc160.json`)

- Pass 8/240 = 0.0333
- Read crashes: **3 stories** (`mc160.test.9` TypeError via list-valued mention
  labels, `mc160.test.26` TypeError likewise, `mc160.test.20` IndexError in
  `discourse.compose` on empty purpose display) — 9 questions lost.
- Note: pass denominator in the runner is all 240 questions (crash stories
  contribute 4 miss rows each in `frontier_eval`).

## Four-way decomposition (`fourway_m0.json`, 60 generated cases per split)

| Mode | dev | holdout (paraphrase verbs) |
|---|---|---|
| given (gold graph + gold query) | 1.0000 | 1.0000 |
| scene (raw passage + gold query) | 1.0000 | 0.0000 (gold plan uses canonical move/give/see; holdout prose uses shift/hand/spot) |
| question (gold graph + raw question) | 0.9667 | 0.3333 |
| both (raw + raw, legacy `decide`) | 0.9667 | 0.9333 |

## Age-5 parallel diagnostic (sealed panel, for contrast only)

Form A 50/50, Form B 50/50 on current `main`. This easy authored panel is already
saturated and is **not** evidence for the >60% gates in the plan; it is recorded
only to prevent "pass on any benchmark" from being mistaken for general comprehension.

## Frozen benchmark inputs

- `evaluation/frontier_benchmarks_v1.json` (article-disjoint SQuAD dev 300 / holdout 600,
  paragraph-disjoint from funnel-240; MC160 60 stories; summary sources 12 dev + 28 holdout)
- `evaluation/prose_holdout_v1.json` (40 stories, 200 questions; isolated authoring, hash-locked)
- `evaluation/prose_dev_v1.json` (12 stories, 60 questions; isolated authoring, hash-locked)
- `evaluation/summary_units_v1.json` (40 passages, hash-locked)
- `evaluation/mc160_open_test.json` (MCTest MC160 test, options omitted, MSR-LA notice)
