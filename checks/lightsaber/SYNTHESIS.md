# Lightsaber graph discovery and four-way diagnosis

**Controlled transfer passed. Independent transfer remains open.** The reader learned novel relation paths from raw observations, answered both endpoints and proposed missing internal links conditionally. No unassisted answer improved on the 504 inspected questions. The graph is currently limited to simple paths through binary roles. A repeatable component is still missing between many ordinary clauses and those roles.

## Diagnosis before implementation

The starting reader was [7a5f250](https://github.com/robosys-labs/cemm/commit/7a5f25015af5ee735c6a80dec344650303bf1d44). The [four-way evaluation](fourway.py) and its inputs were [frozen](https://github.com/robosys-labs/cemm/commit/5860c2693ce9632abe43d3aae7b0a72841784e12) before the production change. There were 116 stories, 462 determinate questions and 42 designated foils. Each arm retained every question, including unresolved requests and missing observations.

| Supplied inputs | Request proposed | Retained | Executed | Selected | Rendered | Exact | Gold in first five | Foil errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Scene and request | 504 | 504 | 426 | 411 | 411 | 203 | 212 | 1 |
| Scene only | 168 | 163 | 163 | 6 | 6 | 4 | 6 | 0 |
| Request only | 504 | 504 | 17 | 13 | 13 | 4 | 7 | 0 |
| Neither | 160 | 155 | 155 | 3 | 3 | 2 | 3 | 0 |

Every stage and the complete serialized item results matched [before](synthesis/before.json) and [after](synthesis/after.json). [Per-question matrix](synthesis/matrix.csv) lists zero-based question slots within each story, selected values and half-open source offsets. The first five follow native binding order, including ties. An execution requires at least one binding. Selection uses the reader's answer with no open dependencies. A tentative estimate can still be available. Rendering requires a matching original span.

| Panel | Questions | Both exact | Scene exact | Request exact | Neither exact |
|---|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 44 | 1 | 3 | 0 |
| Prose holdout | 200 | 77 | 0 | 0 | 0 |
| MC160 open | 240 | 82 | 3 | 1 | 2 |

**What the comparison isolates.** Among determinate questions, 196 were exact only with both supplied. Three more were exact with both or the request alone, two with both or the scene alone, one in every arm, and one in every arm except request alone. No arm matched on the remaining 259. These patterns point to a joint representation problem. They do not identify the percentage of failures caused by each subsystem.

**Limits of the intervention.** The panels have answer keys but lack reference scene and request programs. I wrote partial [scene annotations](synthesis/scenes.json) and [request forms](synthesis/requests.json) together from passages and questions without answer keys in the annotation input. The shared vocabulary and choice of 464 spans favor the paired arm. These are development annotations. They are neither independent gold semantics nor a production curriculum. Some fields reflect an analyst inference or only one part of a compound question. A single binary role cannot evaluate every arithmetic, polar, negative or multi-part request. Exact string scoring also penalizes alternative expressions.

Each story has one scene with its original partitions and distractors. An added role maps to a selected value span. A supplied request specifies a cue, a bound operand and the other port, with no result text or offset. The adapter matches all competing rows for that role. Request proposal and retention are automatic in that arm. When the request is raw, the normal reader interprets it. The same native binder, solver and replay checks run on the intervention. Only the scorer compares against the answer keys. The paired arm's foil error was H25. The text gives two **extra** blocks but the question asks how far Rosa walked. The adapter conflated extra and total distance. The original label was retained.

## Unchanged-source trace

[Snapshot and method excerpts](synthesis/trace.json) record original story H01, the first divergent functions, source hashes, alternatives, activation, withdrawal and historical replay. Document revision 1 has 263 binary partitions. The inline question runs at graph revision 1. Storing the story under root `r` and family `f` produces revision 2. Withdrawal at revision 3 restores the earlier semantic view.

| Requested field | Observed source interval | Native behavior | Supplied binding |
|---|---|---|---|
| What Maya put in the display | 147–180 | A proposed cut has left operand “and filled the display”, cue “with” and right operand “rolls”. The native request has no retained alignment. | rolls, 175–180 |
| Why Maya called the repairman | 182–209 and 211–253 | Rank 1 is “she turned it off and called” with the constraint at question tokens 4–6 unresolved. No answer is selected. | the oven began smoking, 187–209 |

The first observable failure is at relation projection and request alignment, before a correct binding reaches selection. The second question binds a piece of the action and leaves its explanation unresolved. A plausible repair would connect the omitted actor and causal dependency across clause boundaries while preserving alternatives. This trace alone cannot establish that either inference is correct.

## Implementation

[Source](../../cemm_lightsaber/synthesis.py) and [reader entry point](../../cemm_lightsaber/facade.py) use the active ledger, source-owned relation partitions, learned directional correspondences, family predictive update, native constraint solver and replay validation. The graph chart is disposable. It is generated again after corrections or withdrawals. There is no separate inventory of event verbs, synonyms, answer lookups or question templates.

1. Expand linked operand paths in increasing edge count at each new window. A step records an addressed relation and its entrance port. Only equal endpoints unify. A path cannot revisit a node or take two cuts from one occurrence. Contexts remain local to the document, revision and frame scope. A checkpoint retains unexpanded work.
2. Compare the incoming observation with previously frozen proposals before adding its cuts. Search backwards from the observed pair of roles, including their partial extents. Join both to previously reachable endpoints. Retain residual material on incomplete matches.
3. Abstract away participant values. Keep cue identity, port orientation, shared variables and relative occurrence order. Closing a path supplies an equation. Solving it for each other edge creates conditional inverse hypotheses. No inverse becomes a new observation.
4. On a fresh connected path, substitute new operands. A different cue can match through an earlier independently witnessed role correspondence, including a reversal. Preserve competing paths. A repeated assignment cannot test itself. The first example proposes a program. Later observations test it. The two predictive weights are **uncalibrated** match and mismatch weights under the existing family update.
5. The request reads these frozen alternatives in either direction through the existing solver. A single example can produce an estimate. Missing contrast, incompatible evidence, an inferred internal link or incomplete search leaves a dependency open. Each result has a replayable validation at the original cut.

The search supports simple ordered relational compositions. It does not yet generate arbitrary branching programs, simultaneous state writes or new argument types. It retains unresolved input but has no general mechanism to infer an omitted participant from the discourse graph. Processing an unmarked string also does not recover every modal or sign distinction. Explicitly signed, quoted and frozen learning inputs are excluded by the existing ledger policy.

## Atomic evidence

The [focused contracts](contract_synthesis.py) began with a failing three-edge case. Two earlier paths link a manager to an organization, its premises and a nearby landmark. On the fresh path the preview proposes the endpoint before observing any report or question. Forward and reverse requests recover Bay and Mia with eleven addressed witnesses. A version using the reversed relation “houses” works after earlier examples establish its role equivalence. Removing those examples removes that transfer. Removing a middle edge and supplying the endpoint instead leaves Dock available as a hypothesis with an open dependency. Reversing the participant or observation order disrupts the path. Two distinct endpoints stay unresolved.

All 14 focused tests passed. The [intervention audit](synthesis/audit.json) also checks 64 correlated cases from eight orders, two internal connections, two participants and both request directions. The two versions of each pair hold the outer endpoints and questions fixed while switching the middle connection. All 64 selections were correct. Disabling the new projection removed every estimate. A reader using only the unchanging endpoint positions cannot answer both halves. These cases do not contribute to the independent score.

## What transferred on independent prose

| Work allowance | Paths | Stories with paths | Explanations | Partial | Stories with explanations | Incomplete charts | Fresh forecasts | Measured trials |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 15,194 | 96 | 10 | 10 | 5 | 68 | 0 | 0 |
| Four times default | 49,725 | 96 | 49 | 39 | 14 | 44 | 0 | 0 |

The default work allowance is 64 times the number of attested windows. Work counts expansion and comparison operations in the lazy chart. It is not a time bound. Higher allowance resumes the same chart. The 49 explanations are candidate equations, including incidental overlaps. None produced a new predictive application. Conditional transfer accuracy is undefined. The independent score remains **2/462 determinate questions exact** with three answers and no foil answers.

The [preceding-document experiment](experiments/reachability.py) used only earlier stories in the same panel. One previous document left 113 eligible stories with 491 questions. Two left 110 with 478. At default work the shared budget reached paths in just 45 and 35 current stories respectively. Earlier inputs can exhaust the shared queue.

In a separate [budget intervention](experiments/reserved.py) each document kept its initial allowance. That restored local paths in 94 and 91 current stories. At four times the allowance, 70 and 67 current charts completed respectively. There were still zero fresh forecasts or measured trials in either condition. These tests measure source-only opportunities. They do not add questions to the 504. [Shared](synthesis/reachability.json) and [reserved](synthesis/reserved.json) results are separate. The production reader still uses a shared queue.

**Next failure to isolate.** Recover shared incident roles across differently segmented clauses. Record which actor and event alternatives survive before the question, then vary the actor and the event separately. Check whether a fresh role assignment was actually predicted before the observation. Additional path matches alone cannot establish transfer.

## Regression and reproduction

The [regression record](synthesis/regression.json) includes all 953 prior tests and 14 new contracts. The 187 Lightsaber contracts include the focused tests. The remaining suites contain 439 checks, 283 tests and 58 acceptance tests. All 967 passed. The 1,440 order and noise combinations are separate. The isolated wheel reproduced a graph answer, prior-cut replay and withdrawal.

Legacy role recall was unchanged at 123/123. The 240-item SQuAD funnel reproduced every count. There were 26 without a plan, 166 plans without execution, 12 failed audits, 7 hypotheses, 8 unresolved and 21 supported. EM stayed at 0.0417 and F1 at 0.0547. This is a regression check for the older runtime.

Run from the repository root with assertions enabled. The four-way adapter uses scoped instrumentation. Run it in a separate process. Supplying an output path in place of `--verify` writes all four detailed results per question.

```sh
export PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m checks.lightsaber.fourway --verify
python3 -B -m checks.lightsaber.synthesis_eval --verify
python3 -B -m checks.lightsaber.experiments.reachability
python3 -B -m checks.lightsaber.experiments.reserved
python3 -B -m unittest -v checks.lightsaber.contract_synthesis
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
for suite in checks tests acceptance; do python3 -B -m unittest discover -s "$suite"; done
python3 -B -m checks.lightsaber.run 1b
python3 -B -m checks.lightsaber.verify_development
for m in discourse composition_eval discovery_eval change_eval recurrence_eval correspondence_eval; do
    python3 -B -m "checks.lightsaber.$m" --verify
done
python3 -B -m checks.lightsaber.contract_transfer
python3 -B evaluation/funnel.py --roles --out /tmp/roles.json
python3 -B evaluation/funnel.py --n 240 --out /tmp/funnel.json
```

The only earlier diagnostic snapshot change is the line range and hash of `facade._question` after connecting synthesis. All prior diagnostic outputs were preserved. The [initial tests](https://github.com/robosys-labs/cemm/commit/005489a67259f426a92670f2f6199500f2627ace) and [implementation](https://github.com/robosys-labs/cemm/commit/0b1224af6cbb38be484daa4ff438a39f319c7f07) are separately reviewable.
