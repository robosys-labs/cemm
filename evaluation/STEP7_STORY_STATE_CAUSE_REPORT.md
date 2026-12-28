# Step 7 — Derived State/Cause Bridging and Compiler-Plan Templates

Baseline: `ecc2f161` (Step 6). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **Derived fluent bridge** (`templates_from_states`): kernel-derived fluents (owner/custody/location/condition/attribute/…) materialize into the unified kernel with their original intervals. Derived states already covered by a bridged transition for the same `(relation, bearer)` are excluded, so legacy both-open intervals (`blue`+`red` simultaneously active) are not re-imported alongside closed transition intervals.
- **Derived cause bridge** (`templates_from_causes`): kernel causal links become `t:edge` templates between claim-derived cause/effect frames, deduplicated by exact tree and by a per-view signature set across repeated ingests.
- **Compiler-plan → template conversion** (`template_from_plan`): causal-link plans → `t:edge` (open kind becomes a kind hole, matching stored `result`/`purpose` kinds), boundary-state plans → `t:trans` endpoints, state-window plans → `t:window`, state plans → `t:fluent` (sentinel `purpose_of` plans skipped), generic single-event plans → `t:frame`. Frame matching is prefix-insensitive (`frame:r3.2` vs `r3.2`).
- **Predicate-hole rendering:** a hole bound to a frame predicate renders as the bound frame's native display text when available (cause answers as clauses), falling back to the predicate name.
- **Unified comprehension precedence:** direct `goal='Q'` template results return immediately only when `supported`; uncertified unified candidates (direct or plan-bridge, restricted to edge/trans/fluent/window topologies) rescue legacy abstentions only and never displace a legacy graded value. Route accounting in the story runner distinguishes `unified-template` from `native`.

## Measured story results (prose fixtures, unified opt-in, U5 guard)

Receipts: `evaluation/m7_step7_prose_dev_unified.json`, `evaluation/m7_step7_prose_holdout_unified.json` (runner: `evaluation/run_unified_story.py`).

| Fixture | Answerable | Overall | cause | state | foil_supported | unified rows |
|---|---|---|---|---|---|---|
| `prose_dev_v1` | 9/48 (18.75%) | 18.33% | 0.0 | 0.0 | 0 | 0 returned (legacy values precedence) |
| `prose_holdout_v1` | 20/160 (12.5%) | 17.5% | 0.025 | 0.0 | 0 | 0 returned |

Row-level diagnosis (before precedence): unified edge execution finds correct cause frames on dev cause items (e.g. rain/filled-pot, explained-delay) but rendered clause text does not match fixture gold under exact normalization, and legacy hypotheses on the same items take precedence under the rescue rule. State questions remain dominated by event-outcome phrasings (`change`/`happen` manner plans) rather than fluent endpoints; only `become`-type transitions bind distinct from/to values through `t:trans` (unit-tested). This is an honest negative for end-to-end fixture gains in this slice: the unified kernel now *contains* derived states/causes and executes edge/trans templates at row level, but starter question parsing and clause rendering do not yet convert that into fixture passes.

## Verification

Gate: `checks` **355 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default `unified=False` path unchanged (unified precedence code is inert without the flag).

## Next

1. Starter `goal='Q'` grammar taught from reading repairs (not per-fixture templates) so unified question parsing fires end-to-end; measure unified-only SQuAD-dev/MC160 separately from rescue/fallback.
2. Clause-level cause rendering/semantic matching against fixture gold (cause frame display vs proposition text).
3. Close remaining unified `M_gold_port`/`M_op_match` gaps (descriptor ports, predicate scope) per Step 6 harness baselines.
