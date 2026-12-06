# M54 — contextual necessity and occurrence-relative temporal meaning

## Release and architecture

Based on M53, profile `grounded-episode/54`; older journals require replay. Python runtime 14,276 → 14,391 lines (+115, +0.81%). One reusable native relation, `repeated_action(content: meaning)`; no new entity kinds, interaction frames, dependencies or LLM calls. The English adapter adds a resource-need form set and three relative temporal qualifier mappings (`already`, `yet`, `again`). No inherited tests or frozen benchmark expectations changed.

## 1. Contextual prerequisite proofs

`action_pattern_evidence` shares native kind/participant matching between the query-local prerequisite projection and the existing support planner. A generic acquired prerequisite for a native atomic action can specialize to the grounded action of a real episode participant, provided each generic kind has positive native category evidence and each literal participant agrees. The projected proof carries the source requirement and participant type evidence; the normal reasoner and independent answer verifier check the result. Both positive and negative applicable requirements are preserved. No missing rule is interpreted as a denial. No resource instance, permission, action occurrence or actual credential value is invented.

The bounded English construction `I need a password to access my account` (including its explicit negation and yes/no question) composes a resource category and a meaning-valued action through the existing `prerequisite` relation. The purpose composer respects the owned resource/action boundary. In the matched test the source requirement applies to a real customer/account; a key requirement remains unknown. Withdrawing the source removes the conclusion. Historical queries before source acquisition remain unknown. An explicit conflicting local requirement yields both verified proof sides; the existing planner stops at `disputed_requirement`. The generic document statement is not a claim about all real-world authentication methods; it is a source-relative requirement in the bounded model. Contextual prerequisites currently match atomic native actions with concrete participants, not arbitrary composite/quantified action trees or alternate authentication policies.

## 2. Action-relative goal necessity

`Engine.assess_goal_action(meaning, owner=None, bindings=None)` is a read-only assessment of an explicitly stated concrete action goal. It first verifies the exact local owner's `goal` meaning. Missing goal evidence does not fabricate an intention. The existing `assess_action` then evaluates native guards and source-backed resource requirements, including inferred unique associations and current availability. A verified matching occurrence after the latest positive goal step returns `action_goal_observed` rather than continuing to report the prior unmet requirements. Earlier occurrences do not satisfy a newly stated goal. A new goal after a completed attempt reopens assessment. All outputs remain nonauthorizing/noncommitting; occurrence of an intended action is not proof that a larger downstream goal succeeded. This API covers action goals, not automatic selection among alternative plans, necessity of arbitrary actions for desired states, goal cancellation or goal prioritization. It is not a new truth store or executor. The method requires a local actor and concrete atomic action; calling it with a general state goal is not a replacement for existing state-goal support progress.

## 3. Temporal qualification and recurrence

The English adapter composes `It is already online` and `It is not online yet` using existing qualified state meaning and source-local relative-time references. A current observation is not an invented earlier observation, deadline, expectation interval, or completed event. Prior `still` behavior remains unchanged. More complex temporal inquiries, expectation semantics, historical state continuity and arbitrary negation of qualifiers are not implemented by these mappings.

A positive completed report `I restarted it again` retains the same native action/participants, explicit recurrence qualifier, and one distinct occurrence identity through the existing situation compiler. It does not create a second earlier event merely from the word `again`. A query of the form `Did I restart my printer again?` composes `repeated_action` and checks two distinct matching positive occurrence identities from the audited native occurrence ledger, with source provenance. Two event descriptions, requests, different devices or different actors do not establish repetition. A single report with `again` leaves a second occurrence unverified. Withdrawal or historical cutoff can reopen the conclusion. The repeated-action proof uses the exact action content, not fuzzy similarity or implicit elapsed-time inference. Bounded past-query inversion is used; present/habitual and modal repetition inquiries are not newly supported. No specialized prior-event clarification is generated yet solely from `again`. An occurrence does not certify its intended effect.

## 4. Matched development diagnostic and frozen support

`evaluation/necessity_temporal54.py` runs identical public read/ask/native-query/planning probes on both versions, without awarding points for existence of the new API. There are eight new positive/decision obligations and seven negative controls.

| Measurement | M53 | M54 |
|---|---:|---:|
| Matched obligations | 7/15 | 15/15 |
| Positive/decision obligations | 0/8 | 8/8 |
| Negative controls | 7/7 | 7/7 |
| Frozen support comprehension | 38/57 | 38/57 |
| Published support subset | 1/9 | 1/9 |
| Raw flagged missed turns | 14/16 | 14/16 |
| Supported false-answer foils in frozen corpus | 0 | 0 |

The matched development suite is authored, not a blind holdout. No new external support transcript was obtained. The frozen assessment uses 42 cases, 54 turns and 57 obligations, including nine published-excerpt obligations; its unchanged evaluator SHA-256 is `1d9945247075ba4d8048212c0636e66dcf630518cc0ee4082b952df3d43dd884`. The two richer scope/quantity probe mismatches from M51 remain uncounted. The broad score has not improved, despite bounded gains in native necessity and recurrence. The final-runtime receipts are saved in `evaluation/necessity_temporal54_m54.json` and `evaluation/support_assessment_m54.json`.

## 5. Validation and reproducibility

- Inherited full suite: 369/369 (164.248 seconds), before the final past-query scope restriction, goal API refinement and resource-need purpose boundary refinement. `evaluation/test_results54_inherited_full.txt`.
- Final runtime: all seven new focused tests passed (5.147 seconds), including local requirement conflict, current goal versus historical occurrences, no invented earlier event, withdrawal, historical cutoff, source reopen, nonmatching actors/devices, and state qualifiers. `evaluation/test_results54_focused.txt`.
- Final runtime: 54/54 targeted inherited tests across support goal/prerequisite, native feasibility, support continuity, semantic invariants, temporal prose and native root retention. `evaluation/test_results54_inherited_targeted.txt`. The entire inherited suite was not repeated after the narrow final refinements; do not present 376/376 as one complete final-suite run.
- Final runtime: 15/15 matched probes, frozen support 38/57, zero supported frozen foils. Baseline and final matched receipts included.
- Reproduce from package root: `python -m unittest discover -s tests`; `PYTHONPATH=. python evaluation/necessity_temporal54.py result.json`; `PYTHONPATH=. python evaluation/support_assessment36.py result.json`. Use M53 on PYTHONPATH for matched baseline. `M54.patch` contains the source, focused tests and diagnostic changes; `evaluation/runtime54.sha256` identifies final runtime bytes.

## 6. Next architectural work

Need/want/must/should remain incompletely distinguished: action-relative resource necessity and scoped direct requirements now work, but bare nominal needs, arbitrary policy obligations, recommended actions, contextual modality inference, causal necessity across alternatives and goal withdrawal/prioritization require additional work. Temporal qualifiers are retained rather than converted into a fully grounded model of expectations, deadlines or duration. General support comprehension remains weak; next focus should return to real multi-turn support transcripts, including modal pragmatics and goal-dependent troubleshooting, while preserving explicit uncertainties. Incremental semantic dependency scheduling/persistence remains outstanding.
