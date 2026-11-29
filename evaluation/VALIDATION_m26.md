# Milestone 26 — Source-acquired conditional world models

## Scope and architectural changes

M25 could prove source-acquired conditional propositions and independently rehearse native transition contracts. It did not apply those propositions as reusable models of new hypothetical members of an acquired category. M26 connects those paths without adding a parser, another proof engine, a module, or a new lexical binding.

1. **Explicit native result contract.** The core seed marks `acquire_state` as assigning an explicitly described result. The shared transition algebra extracts a finite, same-bearer conjunction of typed state literals. Boolean negatives are explicit false values. Negated enum/scalar values are exclusions, not replacement assignments; disjunctive or otherwise unmodeled results remain unresolved. Exact assignments use existing state validation and effect evaluation. The declared modeled footprint is the specified slots, not a wildcard. Actual ordered events, scenario rehearsal and independent audit use the same contract. The actual history still records invalidation for affected addresses, and only uncovered footprints create unknown-effect gaps. This is a bounded explicit-result semantics, not a claim about unmodeled physical side effects.
2. **Source-model projection.** Opt-in `simulate_sequence(..., learned=True)` extracts top-level, source-backed `if` propositions with exact same-category bearer and finite state-literal guards. It audits source history, verifies the original conditional's proof, and retains its source projection and provenance. An explicit state acquisition licenses a transition; a direct state consequent licenses only a logical inference. These are caller-elected scenario hypotheses for new members of the *exact* category, not universal laws or automatic actual-world updates. Relevant recognized but unmodeled conditionals and retained open conditional fragments are reported; an omitted model conservatively blocks model convergence. Unrecognized source structures cannot be assumed absent. No arbitrary action synthesis, inherited rule execution or autonomous causal law induction is claimed.
3. **Logical/transition convergence.** Existing signed Reasoner verifies instantiated conditional constraints against hypothetical snapshot roots. Inferred state is read-only evidence for learned-model guards and does not create a slot write. Logical conclusions are recomputed after each transition. Enabled transitions evaluate against a shared pre-state, then atomically apply typed writes through `validated_writes`. Model closure runs initially and after each compatible requested native action; it can also run with an empty action list. The ordinary frame guard path remains separate and does not use learned inference receipts as observed physical state. The projection is bounded to direct same-bearer conditional state rules, not general temporal, multi-participant, or functional programs.
4. **Uncertainty.** Missing guards produce structured clarification targets, with upstream targets ranked before downstream ones the model might itself derive. `question_budget` (default 1, range 0–16) limits suggestions, not the record of open guards. Active competing writes and contradictory logical conclusions stop as disputed. A pending guard that could prescribe a conflicting result blocks the relevant choice. Repeated state signatures are reported as cycles, not final states; a round-budget exhaustion is underdetermined. These are synchronous symbolic rounds, not elapsed physical time. The model stops on consequential uncertainty rather than continuing requested actions through a potentially invalid scenario state. `state_is_final_for_selected_model` refers only to the finite projected model, not all facts about the world. No scenario evidence enters actual history, actual events, journal claims or ordinary proof roots.

## Executed validation

| Regression | M25 | M26 |
|---|---:|---:|
| Unit/invariant tests | 127/127 | 139/139 |
| Controlled vocabulary recovery | 21/21 | 21/21 |
| Earlier vocabulary holdout | 17/21 | 17/21 |
| Directional controls | 20/20 | 20/20 |
| Native lexical controls | 60/60 | 60/60 |
| Constructed conceptual convergence | 24/24 | 24/24 |
| Older 12-sentence exposed external corpus | 3/14 | 3/14 |
| M24 five-sentence exposed external corpus | 0/11 | 0/11 |
| M25 six-sentence exposed external corpus | 3/10 | 3/10 |

The 12 new invariant tests cover exact actual-result projection and audit corruption, disjunction, independent hypothetical participants, logical proof versus physical state, conflicting enum outcomes, cycles, question budget, conjunction, scope, history/withdrawal, exact quantities and round-budget exhaustion. The numerical guard test is a native typed input test, not a claim of language acquisition from prose. All earlier tests remain unchanged. Regressions were executed concurrently, so their timing fields are not controlled performance measurements.

## Constructed transfer trial after runtime freeze

`evaluation/runtime26.sha256` records runtime contents before the new trial. `model_transfer26.py` generates twelve nonce category labels and three source sentences per session: a category, a conditional model, and a subsequent conditional. Four direct transition chains, four mixed logical/transition chains, and four conjunctive-guard chains are included. In each case two independent imagined members receive different initial state. Both versions receive the same source text, explicit hypothetical state and ordinary native activation action. M25 uses its available simulation path; M26 opts into the learned-model path. No explicit vocabulary lesson, rule injection or real entity/event is used. The test checks intermediate result (inferred-only when appropriate), final transition, unaffected contrasting instance, source proof/trace and actual-state nonmutation. It is a bounded constructed transfer test, selected to exercise supported semantic forms, not a statistically representative or unrestricted comprehension benchmark. M25 does not provide the learned-model interface; its baseline score is a capability comparison, not a decoding score.

| Obligation | M25 | M26 |
|---|---:|---:|
| All checks passed per session | 0/12 | 12/12 |
| Intermediate prediction verified by test | 0/12 | 12/12 |
| Target state predicted | 0/12 | 12/12 |
| Contrasting participant unchanged as required | 12/12 | 12/12 |
| No actual entities, events, state or lessons | 12/12 | 12/12 |

Initial lexical availability across both versions: 256/268 words (95.52%), 108/120 nonfunction words (90%). Each first classification has 4/5 available words (80%); the only initial unavailable content item in each session is the invented concept label. Source-word availability is measured before every read and does not certify correct contextual interpretation. The rest of the input uses known vocabulary. The caller supplies hypothetical initial state and an existing action, not the learned conditional rules. Full input text, per-word coverage, model and inference receipts, source proofs and scenario state are in `evaluation/model_transfer_m26.json` and `evaluation/model_transfer_m25_comparable.json`.

## External comprehension limitation

No new unrestricted external corpus was selected this milestone. The three previously exposed corpora were rerun unchanged with prior lexical coverage and strict source-backed obligations, including unmapped obligations as failures. The 12-sentence sample has 71/126 (56.35%) available words, 30/85 (35.29%) nonfunction words, and 3/14 verified obligations (zero supported mapped foils). The five-sentence sample has 39/60 (65%) and 13/34 (38.24%) respectively, and 0/11 verified obligations. The six-sentence sample has 51/65 (78.46%) and 21/35 (60%) respectively, and 3/10 verified obligations (zero supported mapped foils). These are unchanged from M25. See `diagnostic_m26_development.json`, `convergence_m26.json`, and `fresh_prose_m26_comparable.json`. Broad external comprehension improvement and unrestricted autonomous interaction-model induction are not established. The primary unresolved issue is acquiring richer relational, functional, temporal and causal structures from ordinary descriptions, especially nominalized actions and reference continuity, then reusing them under native constraints.

## Footprint and compatibility

25 runtime modules in both versions; 10,076 -> 10,345 Python source lines (+269, +2.67%). The English seed is byte-identical. The native seed changes only to declare the explicit-result contract. No external runtime dependencies. Journal profile 26 requires replay of earlier journals; no automatic migration. No controlled scalability or speed improvement is claimed. `evaluation/changes26.patch` is a reviewable source/test diff. Simulation receipts preserve proof dependencies but are not independent certification of real-world causal accuracy. The bounded model projection is intentionally not a full physical simulator, universal rule induction, or counterfactual engine. Next: integrate source-learned multi-participant interaction models and temporal dependencies, then measure knowledge acquisition and subsequent reuse from fresh real documentation with explicit coverage, question costs, foil rejection and unresolved dependencies.
