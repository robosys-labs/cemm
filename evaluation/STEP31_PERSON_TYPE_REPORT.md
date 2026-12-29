# Step 31 — Person-Type Suitability as Frontier Evidence (Abstract vs Person)

Baseline: `31e2d1a8` (Step 30). Gate `>0.62` SQuAD-dev: **NOT MET** (locked holdout untouched).

## Reported failure

`The idea entered the car.` + `Who entered the car?` → legacy `supported 'idea'`; frontier `hypothesis 'idea'` with no type caveat. With both `Maya` and `the idea`, frontier picked Maya but retained idea as an alternative.

## What changed

- `_language_types_persons(view)`: data-driven switch — only languages that actually declare `person`/`animate` forms have a person category to enforce.
- `_person_requested(view, question)`: true when that language is in effect and a question proposal requests `person`.
- `_person_evidenced(view, eid)`: positive evidence only — entity types, witnessed kind membership, curriculum word tags of the display surface (person/animate/pronoun), or a proper (capitalised) surface. It is never inferred from the role expectation.
- Frontier execution: for person requests, an answer without person evidence receives one extra `unknown` in its coverage key (a penalty, never deletion or a violation), is excluded from the clean set, and carries `'person type'` in `missing`.
- `_certify_strict`: strict `supported` for a person request requires person evidence (replaces the narrower `ask_kind == 'person'` candidate-only check).
- Tag-free custom languages declare no person category, so the gate is inert there (probe 15/15 unchanged).

## Deliberately not changed

Legacy `Sapiens().decide` still returns `supported 'idea'` for that question. The neutral-integration contract (`checks/test_neutral_integration.py::test_selection`) deliberately encodes that `who` alone must not impose personhood: after a taught selection constraint is retracted, `stone` remains answerable. Asserting non-personhood from the role expectation would violate AGENTS ("a role expectation is not a type"). Fixing the sole-`idea` case for real requires **acquiring animacy knowledge** (curriculum/participation evidence that `idea` is abstract), which is a grounding-acquisition problem, not a filtering switch. This is recorded as the deeper open item behind the user's diagnosis.

## Verification (U5 guard)

- Target suites (binding, neutral integration, bidirectional, schema prose): 54 tests OK.
- Gate: `checks` **384 OK**, `tests` **283 OK**, `acceptance` **58 OK**.
- Default legacy path unchanged (panels remain at 0 diffs vs Step 30 by construction); probe unified **15/15**.

## Next

1. Acquire animacy/abstractness from language evidence: noun taxonomy lessons (`thing`→`abstract` vs `living`), participation signatures, and teacher corrections into `role_constraints` — so `idea` is *known* abstract rather than merely untyped.
2. Continue port recovery (`M_gold_port`) and operator identity (`M_op_match`) per the measured ceiling.
