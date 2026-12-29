# Step 10 — Expanded School-Grammar Seed and Unified-Only Measurement

Baseline: `fb1fccc1` (Step 9). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## What changed

- **Seed expansion** (`curricula/school_grammar.json`, data only): comparative frame + polar question, reported-speech `t:content` statement, temporal `when` content clause, and guarded pronoun statement/question lessons. Design sources: Universal Dependencies basic relations, VerbNet/FrameNet frame inventories, WordNet-style lexical relations as soft priors — converted to template lessons, no runtime dependencies.
- **Guarded pronouns:** template leaves carrying pronoun surfaces (`person_ref`/`subject_ref`/`object_ref`/`pron_*` tags) never fabricate pronoun-named entities in materialization (unresolved guarded pronouns become `missing_roles`); unified ingest/comprehend defer pronoun-headed templates to bridge/discourse resolution.
- **Unified-only evaluator** (`evaluation/unified_only_eval.py`): parsed `goal='Q'` templates executed on the unified kernel only — no legacy fallback, `no_parse` counted as miss.

## Measured results (U5 guard)

Frozen probe (`evaluation/m7_step10_school_grammar_probe.json`, 11 cases): **unified 11/11**, legacy 8/11. New coverage: comparative polar, reported-speech inner question, pronoun actor via bridge.

Unified-only end-to-end (receipt `evaluation/m7_step10_unified_only.json`):

| Suite | Q parse rate | EM | F1 |
|---|---|---|---|
| SQuAD-dev 300 | 50/300 (16.67%) | 0.0100 | 0.0153 |
| MC160 240 | 91/240 (37.92%) | 0.0167 | 0.0238 |

Honest interpretation: the seed covers simple school forms; real benchmark questions are dominated by embedded clauses, nominal wh-heads, and multi-clause restrictions outside the seed. Unified-only comprehension is therefore far below the legacy frontier channel (structural F1 0.0983) and must not be conflated with the rescue-mode story numbers. The mechanism (tag-free correspondence teaching → unified execution) is validated at probe scale; coverage expansion is the bottleneck, exactly the `H_constructed` diagnosis.

## Verification

Gate: `checks` **356 OK**, `tests` **283 OK**, `acceptance` **58 OK**. Default path untouched (seed application remains explicit opt-in).

## Next

1. Expand seed systematically from UD/VerbNet inventories as lesson data (embedded clauses, nominal wh-heads, comparatives with `than`-phrases, reported questions, subordinate when/if with proper scope handling).
2. Induced Q grammar from reading repairs: derive `goal='Q'` productions from taught `'T'` productions + question markers instead of hand-listing each question form.
3. Re-measure unified-only parse rate/F1 after each expansion; promotion requires unified-only approaching legacy frontier before any default switch discussion.
