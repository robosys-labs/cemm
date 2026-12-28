# Step 9 — School-Grammar Seeding via Tag-Free Template Lessons

Baseline: `57244a9a` (Step 8). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Philosophy and public-resource grounding

Basic reading-school grammar is taught the way a child learns it: utterance↔meaning correspondences, not word-class metadata. The seed is **data only** (`curricula/school_grammar.json`): 22 template constructions (SVO, locative/ditransitive frames, copular fluents, `become` transitions, negation, active/passive, purpose clause, future/intended, subject/object/recipient wh-questions, polar and negative-polar questions, color/where/when questions, why-edge questions) taught through `Language.teach_template` (chart goals `'T'`/`'Q'`, positional slot categories, contrast induction). No runtime code keys on these surface forms; swapping the lesson file changes behavior with zero code change.

External public resources informing the *design* (no runtime dependency, no copied data): Universal Dependencies (basic grammatical relations `nsubj/obj/obl/iobj` → native actor/item/to/location ports), VerbNet/FrameNet (predicate-frame role inventories → `t:frame` role sets), WordNet (lexical relations as soft priors, never hard aliases), and CHILDES-style child-directed-speech acquisition (correspondence-driven slot induction). Future milestones can convert fuller UD/VerbNet inventories into additional lesson files through the same channel.

Application is explicit and opt-in: `Sapiens.apply_school_grammar()` (idempotent per language object). It is **not** auto-applied on unified init (measured pollution of custom-language instances when auto-applied).

## Mechanisms fixed en route

- `teach_template` strips sentence-final punctuation (orthography, not grammar), matching `parse_template`.
- Parse ranking: chart score first (per-token slot penalty `0.04^len(span)` for temporary span productions, so literal-anchored parses beat all-slot parses), specificity as tiebreak (intended/future beats plain on equal scores).
- `t:query` envelope node (mode/holes) unwrapped in `execute_template`; predicate-hole rendering includes attribute/color roles.
- Unified `comprehend` tries all parsed Q trees (supported wins immediately; first hypothesis becomes rescue candidate).

## Measured results (U5 guard)

Frozen probe (`evaluation/school_grammar_probes.json`, receipt `evaluation/m7_step9_school_grammar_probe.json`): **unified 8/8 (baseline 0 parsed)**, legacy frontier 6/8. Probes use novel names/verbs/objects (Mina/Tomas/carry/kettle/water/plant) disjoint from teaching examples (Lena/Omar/buy/give/open).

Unified story measurement with seed applied (`evaluation/run_unified_story.py --apply-school-grammar`, receipts `m7_step9_prose_*_unified.json`):

| Fixture | Answerable | Overall | literal | reference | cause | state | foil_supported | unified rows |
|---|---|---|---|---|---|---|---|---|
| prose_dev | 9/48 (18.75%) | 18.33% | 0.25 | 0.5 | 0.0 | 0.0 | 0 | 3 |
| prose_holdout | 22/160 (13.75%) | 18.0% | **0.122** | 0.3846 | 0.025 | 0.025 | 0 | 11 |

vs Step 8 unified holdout (literal 0.0976): literal skill improved; headline answerable/overall unchanged. Default (`unified=False`) path untouched.

## Verification

Gate: `checks` **356 OK**, `tests` **283 OK**, `acceptance` **58 OK** (new school-grammar generalization test included).

## Next

1. Expand seed from UD/VerbNet-style inventories as lesson data (more clause types: comparatives, reported speech, subordinate when/if, pronoun templates with reference guards).
2. Unified-only SQuAD-dev/MC160 measurement with seed applied (fallback disabled accounting).
3. Clause-level cause rendering matching fixture gold beyond exact normalization.
