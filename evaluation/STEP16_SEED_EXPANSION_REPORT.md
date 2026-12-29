# Step 16 — Seed Expansion: Quantity, Which-Head, Relative and When Clauses

Baseline: `4ad5ab64` (Step 15). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **Seed additions** (`curricula/school_grammar.json`, data only):
  - Quantity statements/questions: `Lena bought three baskets.` (`amount` role) and `How many baskets did Lena buy?` (amount hole).
  - Which-head subject questions with descriptor restriction: `Which boy bought baskets?`, `Which person bought baskets?` (`t:desc attribute` on the actor port).
  - Relative clause statement: `Lena saw Omar who bought baskets.` as `t:content` (parent see-frame, child buy-frame, mode `relative`).
  - Fronted when-clause: `When Omar arrived, Lena smiled.` as `t:content` (mode `when`, factuality unresolved — child not asserted by the link alone).
- **Probe selection fix** (`evaluation/school_grammar_probe.py`): first *clean-coverage* value wins (matching facade rescue semantics), instead of first value overall.
- **Familiarity bonus calibration:** 16× was tried and reverted to 4× on evidence — 16× flipped the state-transition parse (`frame-become` over `t:trans`) and regressed the frozen probe; 4× (Step 15) keeps ranking correct.

## Measured results (U5 guard)

Receipts: `evaluation/m7_step16_school_grammar_probe.json`, `evaluation/m7_step16_unified_only.json`.

| Metric | Step 15 | Step 16 |
|---|---|---|
| Probe unified (14 cases) | 11/11 (11-case set) | **14/14** (legacy 9/14) |
| SQuAD unified-only parse | 214/300 (71.33%) | **231/300 (77.0%)** |
| SQuAD unified-only EM/F1 | 0.0167 / 0.0299 | 0.0167 / 0.0271 |
| MC160 unified-only parse | 219/240 (91.25%) | **221/240 (92.08%)** |
| MC160 unified-only EM/F1 | 0.0250 / 0.0543 | 0.0292 / 0.0547 |

New probe coverage: how-many amount answers, which-person subject identification, relative-clause actor identification — all pass unified-only while legacy fails which-person/relative. Real-benchmark unified-only F1 is essentially flat (parse coverage up, execution quality unchanged): loose induced parses still dominate selection errors.

## Verification

Gate: `checks` **360 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (seed remains explicit opt-in via `apply_school_grammar()`).

## Next

1. Parse-quality over parse-rate: slot-type filtering inside chart packing (familiarity-aware beam retention), nominal wh-head descriptor execution checks.
2. Embedded-clause questions (reported speech questions, subordinate when/if with scope-safe execution).
3. Unified-only approaching legacy structural F1 (0.0983) before any default-switch discussion.
