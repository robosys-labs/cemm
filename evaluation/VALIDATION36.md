# Milestone 36 — semantic self-checking and conversational clarification

## Scope

This release targets recognizing unsupported, ambiguous, incomplete or incompatible interpretations, not maximizing answers on the exposed support assessment. The native substrate, source provenance, scoped claims, existing clarification lifecycle and replay are retained. No new dependencies or external LLM calls. The old journal profile is incompatible; replay original source material into profile `grounded-episode/36`.

## Reproducible support diagnostic

Same 42 purposively selected cases, 54 turns, 57 native semantic obligations and foils as the corrected M35 assessment. M35 results are preserved in `evaluation/support_m35.json`; M36 evaluator adds `assess_turn` to the existing probes. No seed expansion for the support text except the native agent/identifier disjointness constraint. This is an exposed development corpus, not a new holdout. Some unmet obligations also reflect unmapped query identities; these are not independently confirmed errors in the decoder. M35 flags are measured from source statuses partial/unresolved; M36 flags use the new turn assessment. The criteria are comparable indicators of a detected gap but not the identical API.

| Diagnostic | M35 | M36 |
|---|---:|---:|
| Complete obligations | 30/57 | 30/57 |
| Turns with unmet obligations | 24 | 24 |
| Flagged among those turns | 22/24 | 24/24 |
| Supported foils | 1 | 0 |
| All selected obligations satisfied, no detected blocker | 27/30 | 28/30 |
| Clarification available on turns with unmet obligations | not measured | 24/24 |
| Published support obligations complete | 0/9 | 0/9 |

All seven published support turns are flagged. Of the 24 turns with unmet obligations, 23 need clarification and one has an incompatible participant. Two of the 30 gold-passing turns still warrant follow-up: pipe category and printer restart outcome. This is not a measured false-alarm rate; the selected obligations do not exhaust the meaning of each turn. Question relevance/answerability has not been independently rated by humans.

## Changes

- `core_seed.json`: agent and identifier disjointness; `world.py` exposes a specific typed role conflict rather than accepting the incompatible interpretation. `language.py` and `grounding.py` retain that conflict when there is no valid alternative; a valid alternative is not discarded merely because another candidate conflicts. No blanket assertion that all unfamiliar roles are impossible.
- `Engine.assess_turn(from_step=None, question_budget=2)` uses current native grounding evidence, blocked interpretations and relevant existing clarification targets. The latest active textual source is the default scope; `from_step` covers a source range. Reports no_input, no_detected_gap, needs_clarification, incompatible, needs_observation or disputed. Reports do not certify truth or authorize action. Earlier open questions and bounded additional questions are counted separately.
- `clarification.py`: focused questions for missing participants, unresolved nominals, conflicting evidence and temporal ambiguity. Direct explicit rephrasing can replace the blocked source with a revision. Contradiction questions distinguish simultaneous signed claims from normal chronological state transitions; not a general contradiction solver.
- `language_en.json`: bounded same-form tense inventory (reset/read/put/shut); direct first/second/plural pronoun bare readings in chronological mode may need clarification. Explicit affirmative did can ground a completed non-stative event. This is deliberately conservative, not universal tense acquisition.
- `category_definition` uses the ordinary native descriptive decoder on a speculative world fork for an exact target classification to a known kind. It rejects unrelated or unsupported definitions without changing the journal. A validated natural-language reply is stored with its raw source and replayed through the same check. The existing concept receives category evidence without creating a new entity or resetting discourse. This is a narrow clarification bridge, not general documentation-to-conversation integration.
- Existing outcome clarification distinguishes a completed action from the observation of its effect. Neither the report nor the clarification loop executes an external action.

## Reproduction

From the project root:

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support36.json
sha256sum -c evaluation/runtime36.sha256
```

The nine new tests in `tests/test_self_awareness36.py` cover incompatible and valid agents, open knowledge versus impossible role assignments, natural conversational category definitions, replay and withdrawal, same-form tense clarification and rephrasing, unknown outcomes, direct contradictions versus sequential updates, and bounded nonasserting turn reports. Full test receipt: `evaluation/test_results36.txt`. Support diagnostic receipt: `evaluation/support_m36.json`.

Example:

```python
from cemm_grounded import Engine
with Engine(chronological=True) as e:
    e.read('I received a passcode.', speaker='customer', addressee='helper')
    r = e.assess_turn()
    assert r['status'] == 'needs_clarification'
    e.respond(r['questions'][0], 'A passcode is a password.')
    assert e.assess_turn(from_step=1)['status'] == 'no_detected_gap'
    e.read('It is invalid.', speaker='customer', addressee='helper')
```

## Limits and next steps

`no_detected_gap` is not a proof of complete comprehension or truth. The engine can still select a wrong but type-compatible candidate, fail to model an implicit role, or miss contradictions involving complex scope and context. The new disjointness can conservatively reject figurative or scoped impossible-event descriptions. Same-form tense handling may over-question clear human contexts. Questions are generated within existing bounded lifecycle, not yet ranked for human information gain or autonomously dispatched to knowledge sources. General policy comprehension, arbitrary definitions in documentation and conversational reuse, learning support procedures from outcomes, and natural response realization remain incomplete. Next: test frozen runtime with unseen ordinary dialogue, including coherent novel uses and deceptive plausible readings, and measure question-answer recovery and unnecessary-question burden. Do not tune on the holdout or equate abstention with comprehension.

Final regression: **214/214 passed**, 36.929 seconds in the release run. Both the runtime hashes and diagnostic receipt correspond to the final source.
