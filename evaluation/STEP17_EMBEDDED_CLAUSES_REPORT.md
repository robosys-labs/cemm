# Step 17 — Embedded-Clause Seed and Wider Chart Beam

Baseline: `3f443268` (Step 16). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched). Receipts in this report are pre-seal measurements; the seal note is regenerated at commit time from these numbers.

## What changed

- **Seed additions (data only):**
  - Reported-speech question: `What did Lena say Omar bought?` as `t:content` (say-frame parent, buy-frame child with item hole) — inner-clause answers now parse through the content link instead of flattening.
  - Conditional statement: `If Lena buys baskets, Omar will smile.` as `t:content` (mode `if`, factuality unresolved; both frames intended/future — child is never asserted by the link alone).
  - Why-questions now use an open causal-kind hole (`?h:kind`) instead of a hardcoded `purpose`, matching stored `result`/`purpose`/`enable` links alike.
- **Wider chart beam:** unified ingest/comprehend and the unified-only evaluator parse with limit 16 (was 8), reducing correct-parse pruning by score-bucket caps.
- Probe hygiene: a temporal `when-why` case was removed rather than forcing a causal reading of a temporal clause (why-questions match causal edges only; when-clauses remain content links).

## Measured results (U5 guard)

Receipts: `evaluation/m7_step17_school_grammar_probe.json`, `evaluation/m7_step17_unified_only.json`.

| Metric | Step 16 | Step 17 |
|---|---|---|
| Probe unified (15 cases) | 14/14 | **15/15** (legacy 10/15) |
| SQuAD unified-only parse | 231/300 (77.0%) | 231/300 (77.0%) |
| SQuAD unified-only EM/F1 | 0.0167 / 0.0271 | **0.0200 / 0.0315** |
| MC160 unified-only parse | 221/240 (92.08%) | 221/240 (92.08%) |
| MC160 unified-only EM/F1 | 0.0292 / 0.0547 | 0.0250 / 0.0510 |

Small SQuAD gain, MC160 mixed (EM down, F1 roughly flat). Parse coverage unchanged by wider beam on these suites (correct parses were already retained); gains come from reported-question shape coverage.

## Verification

Gate: `checks` **360 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched.

## Next

1. Slot-type filtering inside chart packing (retain familiar/compatible parses under beam pressure, not only post-hoc selection).
2. Nominal wh-head execution checks (descriptor restrictions as hard-ish filters when domain exists).
3. Unified-only approaching legacy structural F1 (0.0983) remains the promotion bar.
