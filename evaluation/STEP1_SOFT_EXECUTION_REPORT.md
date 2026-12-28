# Step 1 — Per-row three-valued soft execution (2026-12-28)

This checkpoint completes the first step of the native comprehension plan:
soft query-plan terms are now evaluated independently against every surviving
hard row in `logic.execute(partial=True)` instead of being collapsed into one
plan-wide status.  `frontier.py` consumes the per-row coverage produced by
`solve_partial` directly; `coverage_by_value` remains as a consistent
diagnostic helper built on the same prepared per-row evaluator and is no longer
recomputed by the frontier executor.

## Behaviour changes

- Hard join rows are never deleted by soft satisfaction.  Each soft term is
  prepared once (probe relation plus local-domain check; probe materialization
  is indexed on external binding keys and no longer silently cut at `beam*32`).
- Per row: a matching probe expands the row as `satisfied`; no match with a
  local domain value on that row's event/subject is `violated`; no local domain
  evidence is `unknown`.  Unknown and violated rows are retained with their own
  coverage for ranking.
- Per-value coverage is the best explanation row under the lexicographic tier
  `(violated, -satisfied, unknown)` — contradictions first, then satisfied
  count, then unknown count.  No tuned penalty constants are introduced.
- Exhausting `max_assignments` during probe materialization or row expansion
  returns the explicit `incomplete` result instead of silently dropping rows.
- `frame_label` keeps whole-phrase matching for multi-token labels and existing
  single-token head matching; taught `plural_rules` remain the only morphology
  used.  `label_role` no longer matches a token inside a longer alias phrase for
  multi-token labels.
- Strict `decide()` no longer surfaces an uncertified frontier hypothesis as a
  value: only certified `supported` frontier decisions return from
  `decide()`; graded `comprehend()` still returns the honest `hypothesis`
  candidate.

## Gate (PYTHONHASHSEED=42)

| Suite | Result |
|---|---|
| `checks` | 321 OK (313 before, +8 in `checks/test_soft_per_row_coverage.py`) |
| `tests` | 283 OK |
| `acceptance` | 58 OK |

## Unchanged external panels (flip-diff against pre-Step-1 HEAD `69965549`)

- Sealed panel: 40/40, identical to HEAD.
- Blind panel: 40/40, identical to HEAD.
- Gutenberg fables panel: 17 pass / 13 miss / 0 wrong; all grades identical.
  One miss changed only its diagnostic status (`unknown` -> `unresolved`) for
  “Milkmaid Dreams” (`What did the maid think she would buy by the end of the
  year?`, value still `None`, estimate unchanged).
- Fresh panels: 50/50 and 39/39, identical to HEAD.
- Neutral integration panel (188 items, literal/fresh/prior): 158 pass / 30
  miss / 0 wrong, identical to HEAD.

## Development measurements (U5 guard active, frozen dev split only)

SQuAD-dev 300, graded `comprehend` with the pretrained lexical language and
fallback config `fallback_lex.json` (lexical alignment preferred on structural
unknowns), U5 weights forbidden:

- EM 0.0733, F1 **0.1889**, `supported` 0.
- Structural-only arm (same language, default config): EM 0.0567, F1 **0.1074**.
- Both are within rounding of the M5 dev readings (0.189 / 0.107): Step 1
  changes execution/coverage semantics, not passage-to-candidate generation.
  The pre-registered >0.62 dev gate remains **NOT MET**; locked holdout was not
  run.

Standing funnel harness (`evaluation/funnel.py --n 240`, legacy `decide`):
stages identical to baseline — `plan_no_execution` 166, `no_plan` 26,
`executed_but_audit_fails` 12, `covered_decide_supported` 21,
`covered_decide_hypothesis` 7, `covered_decide_unresolved` 8; EM 0.0417,
F1 0.0547.  Role decode accuracy 123/123.

Partial-binding upper-bound diagnostic on the same 240 sample: gold present at
strict `?answer` 11/240 (4.58%), hard-requirement-only items 108 (6 gold);
top-1 binding option F1 0.1394, best binding option oracle F1 0.3159, any-option
oracle F1 0.3416.

Story gates after Step 1 (structural frontier, graded `comprehend`):

- MC160 open-answer: 11/240 (4.58%), no ingestion crashes; statuses unresolved
  78 / hypothesis 150 / unknown 12.
- Fresh prose dev: answerable 18.75% (48 items), overall 21.67%, foil
  `supported` rate 0.0; by skill cause 0.0, literal 0.25, reference 0.5,
  state 0.0.
- Fresh prose holdout: answerable 10.62% (160 items), overall 14.5%, foil
  `supported` rate 0.0; by skill cause 0.0, literal 0.0732, reference 0.3333,
  state 0.025.

All lockstep story/dev gates remain far below the pre-registered >0.60 targets.
These negative results are the baseline for the next native-architecture steps
(multi-operator frontier query plans, native answer rendering/certification,
state/causal continuity, and sense-factor lexical grounding).
