# Milestone 40 — goal-directed procedure reasoning

## Scope and reproduction

M40 extends the unchanged M39 seed and native temporal/event/proof substrate. Profile `grounded-episode/40` requires replay of older journals; no migration or cross-profile bundle import is supplied.

```sh
python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures40.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support40.json
sha256sum -c evaluation/runtime40.sha256
```

- 249/249 regression tests passed (239 previous, 10 new), 68.455 seconds in the release run. Output: `evaluation/test_results40.txt`.
- The frozen 54-turn support assessment was rerun: 30/57 verified obligations, 24/24 turns with unmet obligations detected, zero supported test foils. Receipt: `evaluation/support_assessment_m40.json`.
- Runtime 12,454 -> 12,613 Python lines (+159; 1.28%). No new seed bindings, dependencies or LLM calls. Native audit, inference and source journals are unchanged.

## Native implementation

1. Existing goal meanings support an explicit desired state with a distinct bearer, e.g. `I want my printer to be online.` The copular state is resolved by the existing predicate and nominal decoders and retained inside `goal(owner, content)`, not asserted as a present state. Unknown desired-state forms still expose a gap. No inferred desires or implicit success conditions.
2. Generic instructions with explicit `then` compose ordered atomic directives into the existing `before` scope nested inside `request`. Leading conditional guards remain outside the request; a condition on a subsequent step remains inside the sequence. Plain `and` is not treated as temporal precedence. Cross-step references use the existing generic participant scope, including adjunct participants. Ambiguous pronouns, existential dependencies, embedded sequences, and ambiguous trailing conditional attachment are rejected conservatively. Category dependencies in ordered directives use the existing M37–39 retrieval/admission cycle.
3. `Engine.support_progress(bindings, after_step=0, goal=None)` is a read-only proof-backed view, not a workflow execution engine. It uses the existing support binding and possession checks. Native goal extraction requires a unique verified state goal of the explicitly bound person after the case boundary; alternatively the caller supplies a native local-state formula. Multiple goals require clarification. Matching action occurrences are independently audited and verified, and each match must be strictly later than the previous step. Historical guard proofs are obtained before matched events; missing observations are not interpreted as false. When a guarded step is denied, the implementation conservatively advances the cursor to its check point (the matching event step, or the current step if none) and does not credit earlier subsequent events. This can miss valid historical branch paths. Requests, negated actions, and a single event repeated in a procedure do not count as completed steps. Possession checks apply to current case context, not all historical moments.
4. The view distinguishes `candidate`, `needs_observation`, `goal_not_met`, `goal_met`, `steps_completed`, and unresolved binding/possession/source/condition/goal cases. If the goal is verified and pertains to the procedure participants, it stops recommending steps. Without an explicit goal, completed steps are not success. A goal proof is evidence for the state under the current admitted episode, not proof of objective external truth. A goal_met result need not contain a completed step list. No causal relevance is inferred from overlapping participants. The host must select bindings and case boundary; same-step phased events, more than eight steps, quantified steps and cross-document procedures are not generally supported. Only up to 16 plans are returned. No automatic selection among competing procedures, execution authorization, or causality certification.
5. Generic procedures transfer with the existing source-only bundle. Re-decode, replay, independent audit and source withdrawal are verified. Customer events/goals are not exported. M38 empirical outcome grouping is unchanged; shared privacy-safe empirical learning and discovery of new procedures from experiences remain outstanding.

## Authored proof demonstration

Procedure: `If your printer is offline, restart it, then if it is offline, check it.`

| Input | Native result |
|---|---|
| My printer is offline. I want my printer to be online. | candidate restart; goal denied |
| I restarted it. | needs_observation; one verified occurrence |
| It is offline. | candidate check; guard verified |
| I checked it. | goal_not_met; both occurrences verified |
| It is online. | goal_met; verified current state, no next action |

The test also stops when the goal is met immediately after restarting. Full receipts in `evaluation/procedures_m40.json`. Ten focused tests cover goal semantics, ordering/conditional scope, repeated actions, unrelated goals, negation and requests, local possession, historical guard checks, transfer/replay/withdrawal, and document-driven category dependency retrieval. The language realization shown in summaries is an explanatory rendering of native candidate/status receipts, not a demonstrated generated support response.

## Fresh published procedure diagnostic

Three purposefully selected public support excerpts were evaluated on both M39 and M40. Both admit 0/3 complete procedures; none create situated history or events. Exact source URLs/text, original acquisition attempts and direct decoding diagnostics are retained in `evaluation/procedures_m39_baseline.json` and `evaluation/procedures_m40.json`. The passages are not random or blind and the test does not claim complete independent semantic evaluation of failed fragments.

| Source | Challenge | M40 result |
|---|---|---|
| Google One Help, storage issues | Sign out and sign back in | Phrasal action grounding unresolved |
| Microsoft Support, Windows Update | Restart PC and check updates | Topic retrieval missed `PC` vs `computer`; direct decoder also unresolved |
| Microsoft Support, screen-reader updates | Keypress until reported UI message, then continue | Tab-key reference and UI/termination scope unresolved |

The new test explicitly calls the decoder in addition to acquisition so a retrieval miss is not confused with successful comprehension. No actual product account, customer session, or live UI is accessed. The general support benchmark remains unchanged, and the three prior M38/M39 difficult published excerpts are not resolved by this iteration. This is a narrowly demonstrated procedural mechanism, not unrestricted support prose competence.

## Next work

- Target unknown action and relational meaning from documentation, especially common multiword actions; ground UI controls and reference ownership.
- Learn multi-sentence procedures without flattening numbered order, branch/termination scope or document references; ask when ordering or referents cannot be justified.
- Integrate unmet goals and discrepant observed outcomes with the native learning-target lifecycle, acquiring alternatives or conditions rather than executing guesses.
- Discover and validate candidate procedure sequences from independent episodes with privacy-safe provenance, counterexamples and source withdrawal. Do not equate temporal association with cause.
- Test a real approved product knowledge base, followed by a genuinely held-out transcript corpus. No live crawling, automatic empirical synchronization, or autonomous support execution is claimed.
