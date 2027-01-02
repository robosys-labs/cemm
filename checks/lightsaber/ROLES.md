# Which answers depend on another clause?

**Three additional exact answers depended on a second mention. All three were also recoverable by position. No independent question demonstrated transfer of a learned event or an omitted role.**

The reader now builds source-local arguments across differently segmented clauses. It still depends heavily on repeated text. The 504 questions come from 116 previously inspected stories. They are independent of the new controlled examples. They are neither a fresh blind holdout nor 504 independent samples. The [protocol](roles/protocol.json) pins the comparison to [the previous reader](https://github.com/robosys-labs/cemm/commit/d00136633ab0e0941dbd7a2dc50dc8e4140ad260).

## Unassisted results

Each question used an empty reader, its unchanged passage and no lessons or updates. Scoring used the original case-insensitive, whitespace-normalized keys. Only selected answers counted. The 42 questions without an answer key were scored separately as foils. The [paired audit](roles/audit.json) records the story, question hash, current and previous answers, hit flags and intervention outcome for every item.

| Panel | Questions | Candidates before → after | Answers before → after | Exact before → after | Wrong before → after |
|---|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 10 → 11 | 0 → 1 | 0 → 1 | 0 → 0 |
| Prose v1 | 200 | 43 → 44 | 0 → 3 | 0 → 2 | 0 → 1 |
| MC160 open | 240 | 102 → 102 | 3 → 3 | 2 → 2 | 1 → 1 |
| All | 504 | 155 → 157 | 3 → 7 | 2 → 5 | 1 → 2 |

5/462 determinate questions were exact (1.08%). 455 went unanswered. There were no lost exact answers and no false answers on the 42 foils. Six keys appeared among the first five candidates. No correct new selection had already been the earlier top estimate.

### What changed in the reader

The [role index](../../cemm_lightsaber/roles.py) aligns maximal shared spans in distinct windows within one document, revision and scope. It stores both source addresses. Repetition creates a possible argument boundary. It supplies no extra independent vote. Short interrupted windows retain their own addresses. A pair of adjacent constructions can share an omitted argument when the same relationship recurs with varying assignments. That interpretation stays conditional.

The graph can refine an endpoint using a mention available before the outcome, outside the path being explained. The other path remains available. The query stage can use a witnessed span next to an ordered request fragment. It still assumes a single open argument at an end of that fragment. This is a structural restriction. There are no new language-specific words, name lists, casing tests, benchmark IDs or answer rewrites in the learner.

### One unchanged case

In H32, the first window contains “His sister Yasmin held the spool while Omar climbed carefully”. The other window contains “so Yasmin suggested using a stick”. All offsets below are half-open character offsets in the original passage. [Trace records](roles/trace.json) include source hashes, revisions, ranks, unresolved dependencies and the relevant function locations.

| Stage | Observed result |
|---|---|
| Request | Who held the spool while Omar climbed? |
| Earlier projection | An incomplete binding beginning “while Omar climbed” ranked first with an outstanding constraint. No answer was selected. |
| First useful change | The shared span narrows the left argument in [106,206) using the mention in [257,263). The remaining words in the request still have to align. |
| Current projection | Yasmin ranked first with both witnesses and no open dependency. A single candidate's weight of 1 does not establish semantic correctness. |
| Mask only the other mention | No answer |
| Equal number of unrelated characters changed | Yasmin |
| Correct stored source, replay prior revision, withdraw source | No answer, then Yasmin, then no answer |

All 504 disabled-arm answer, estimate and weighted-candidate signatures matched the archived run. For each new selection, the audit masked just the matching text outside the target window, preserving character positions, whitespace and the question. The target remained unchanged. All four selections disappeared, including the wrong one. All four survived unrelated edits and were restored by prior-cut replay. These edited checks are separate from the independent score.

| Changed item | Selection | Scoring and limits |
|---|---|---|
| A Quiet Game, 40 | The baby | Exact. Both other mentions were masked together. |
| H21, 100 | Nguyen | Wrong. The key requires Mr. Nguyen. The existing unit splitter cuts at the internal period in both mentions before role discovery. |
| H32, 158 | Yasmin | Exact. The whole phrase “his sister Yasmin” was also accepted. |
| H39, 193 | Sam | Exact. The whole phrase “vet technician Sam” was also accepted. |

The existing error in MC160 story 50 remains. “It” was selected for “fishing pole”. A separate repeated conjunction proposed in H36 stayed unresolved at an interrupted boundary. Neither issue was repaired by a new vocabulary exception.

### Comparison with position

[Three local controls](roles/positions.json) searched all 504 questions for the request minus one end token. Each used the first word, last word or whole adjacent phrase when unambiguous, retaining the old reader otherwise. Eleven questions had such a local match. These additional comparisons test selectivity as well as recall.

| Selection method | Exact | Wrong |
|---|---:|---:|
| Original reader | 2 | 1 |
| First word | 2 | 10 |
| Last word | 5 | 7 |
| Whole adjacent phrase | 7 | 5 |
| Shared roles | 5 | 2 |

The whole phrase recovered two more answers and made three more errors. The trace isolates both extra hits. In H08 an unrelated candidate argument has the same spelling as the first question word, so the reader treats the requested role as already filled and misses Coach Diaz. In MC160 story 14 the reader retains “The chipmunk” as its estimate with extent and interference unresolved. Neither estimate nor replay establishes a correct interpretation.

## Why the learned construction did not transfer

[Source-only instrumentation](role_trace.py) observed the native variation checks before asking questions. A template consists of two adjacent clause partitions sharing an argument, with the two predicate spans and their port directions held fixed. It needs more than one assignment and variation in both arguments of each partition. Counts include overlapping windows of prior stories and cannot be treated as independent evidence.

| Prior stories in the same panel | Eligible stories | Questions represented | Templates examined | Repeated | Both clauses varied | Omitted roles proposed |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 116 | 504 | 507 | 4 | 0 | 0 |
| 1 | 113 | 491 | 1,000 | 8 | 0 | 0 |
| 2 | 110 | 478 | 1,465 | 12 | 0 | 0 |

The reader found 10,883 span links across 116 passages and proposed interrupted attachments in 98. None of those counts measures correct role assignments. The first observed failure for learned omission is the absence of contrasting examples under that representation. Exact paired cues and fixed orientations leave little room for paraphrase. Whether a less restrictive representation can preserve role identity is still open. Simply accepting a single co-occurrence would also fit accidental overlaps.

[Graph search](roles/synthesis.json) produced 19,255 paths, 28 partial explanations and zero forward predictions at default work. At four times the allowance it produced 67,614 paths, 180 explanations, one inverse hypothesis and zero forward predictions. The inverse linked “liked this” to “this” in MC160 story 24. It did not predict a measured outcome. 69 default and 44 extended searches were incomplete. [Shared budgets](roles/reachability.json) and [per-document budgets](roles/reserved.json) both produced zero forward trials with one or two prior stories. There is no conditional accuracy estimate from zero trials.

The [four-way diagnostic](roles/fourway.json) scored 5 exact with neither interpretation supplied, 6 with an analyst scene, 4 with an analyst request and 203 with both. The last three are assisted diagnostics on the same questions. No analyst interpretation entered the unassisted run.

## Reproduction

The [first nine contracts](https://github.com/robosys-labs/cemm/commit/a659a9dff8f8089bc693199655e9a07e168920d1) initially produced six failures and one error. The [implementation](https://github.com/robosys-labs/cemm/commit/f5f9e4cc2ad94a9a4b28d48df90f47c5c482e236) passed all [12 focused tests](contract_roles.py). Changing only the second mention changes the selected extent from Ina Vale to Vale on a fixed target. In the controlled omission example the estimate is absent after zero and one example, present after two, absent after withdrawal and present again under replay. It remains conditional throughout. A separate graph example tests new participants in both directions.

The [regression record](roles/regression.json) covers the 967 existing tests and 12 new ones. The 1,440 order and noise checks are separate. Each of the five earlier event-position controls was also rerun on all 504 questions. No event projection was eligible. The older runtime's role sample stayed at 123/123. The SQuAD sample stayed at 26 without a plan, 166 without execution, 12 failed audits, 7 hypotheses, 8 unresolved and 21 supported. Exact match stayed at 0.0417 and F1 at 0.0547. An isolated wheel reproduced the graph answer, withdrawal and prior-cut replay.

Earlier result files remain available. The two development diagnostics have updated function locations and source hashes. The four-way and graph verifiers now use separate current snapshots. [Versioned deltas](roles/deltas.json) record changed expectations against the original files for the other affected evaluators, including the added wrong answer. The verification runs keep the new reader active. The paired audit and its detailed traces switch role inference off for the comparison with the historical reader. The original source and question hashes, answer keys and scoring rules are unchanged.

Run each module in its own process with assertions enabled.

```sh
export PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest -v checks.lightsaber.contract_roles
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
for suite in checks tests acceptance; do python3 -B -m unittest discover -s "$suite"; done
python3 -B -m checks.lightsaber.run 1b
python3 -B -m checks.lightsaber.contract_transfer
python3 -B -m checks.lightsaber.verify_development
for m in roles_eval role_trace experiments.role_positions fourway synthesis_eval discourse composition_eval discovery_eval change_eval recurrence_eval correspondence_eval; do
    python3 -B -m "checks.lightsaber.$m" --verify
done
for m in reachability reserved; do python3 -B -m "checks.lightsaber.experiments.$m"; done
for m in first last left right copy; do python3 -B -m checks.lightsaber.experiments.position "$m"; done
python3 -B evaluation/funnel.py --roles --out /tmp/roles.json
python3 -B evaluation/funnel.py --n 240 --out /tmp/funnel.json
```
