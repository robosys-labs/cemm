# M100 — Continuous native attention

## Objective and implementation
M99 is the unchanged baseline. M100 moves contextual preference from the post-search conversational readout into the native graph path computation. A sparse attention state follows each surviving path; the same state supports conversational focus. Source-owned lexical mentions and active operation anchors contribute weak activation even when no proposition survives. Positive independent matrix controllers, other participants, native predicates and controller/predicate coordinates contribute stronger activation. The same source evidence is merged by maximum rather than summed across representations. Each source unit decays activation; repeated independent mentions reactivate it. A dependent pronoun binding does not reinforce its own controller identity. Existing native validity/role checks run before relative attention is computed over feasible choices. The state is cached in the graph frontier; weak source evidence participates in the prefix cache key. The source activation chart also consumes attention from the prior unit, using the same recurrence, and reports prior role and frame activation. The preexisting role-domain cap remains; attention only reorders retained compatible roles. It does not prune graph paths or alter verification/learning admission. No new seed words, native predicates or runtime modules.

Heuristic parameters: per-unit decay 0.5, floor 0.05, cap 3; source nominal activation 0.35, source operation activation 0.2, matrix controller 1.4, other independent participant 1, native predicate 0.5, controller/predicate coordinate 1. Reference competition uses a bounded log ratio (scale 2.3, cap 3); same-span, same-controller, same-participant native operation alternatives can receive a smaller frame/owner preference (combined penalty at most 1). These are experimental weights, not learned probabilities. No new proof is licensed by attention. No backward smoothing or independent instance identity is implemented.

## Paired selection observations
`evaluation/attention100.py` was run using the M99 source and the final M100 implementation. Six authored language diagnostic scenarios (not independently sourced, nor unambiguous truth labels) and two manually supplied native operation competitions isolate selection from candidate generation.

| Scenario | M99 weight of preferred candidate | M100 | Graded readout M99 -> M100 |
|---|---:|---:|---|
| Recent container (`it` after two descriptions) | 0.818 | 0.820 | probable -> probable |
| Device as controller (`A device has a container. It is warm.`) | 0.500 | 0.678 | unknown -> probable |
| Child as recent actor (`he`) | 0.440 | 0.770 | unknown -> probable |
| Dog reactivated before next `he` | 0.416 | 0.842 | unknown -> probable |
| Dog across an undecoded source unit | 0.881 | 0.938 | probable -> probable |
| Repeated earlier device versus recent container | 0.818 for container | 0.654 | probable -> probable |

All corresponding strict queries remain unknown. These are proportions over retained graph alternatives, not estimates of factual correctness. The controller case remains below the native graph winner margin despite a probable conversational answer. The operation controls use supplied `eat` and `drink` candidates with the same subject/object, not an external-language ambiguity test. Both were tied 0.5/0.5 in M99. M100 prefers the earlier matching native operation with relative weight 0.731 in both controls, retaining the alternative and withholding verification. Rank receipts are generated before questions and remain unchanged after them.

## Frozen external corpus
Manifest unchanged. Results of the final rerun:

| Metric | M99 | M100 |
|---|---:|---:|
| Graded correct | 6/25 | 6/25 |
| Strict correct | 4/25 | 4/25 |
| Graded missed | 18/25 | 18/25 |
| Graded scorer-incorrect | 1/25 | 1/25 |
| Appropriate abstentions | 10/10 | 10/10 |
| Source units with lexical graph candidates | 11/40 | 11/40 |
| Units with active contracts and no graph candidate | 15 | 15 |

The scorer-incorrect beaver purpose response remains structurally correct on the earlier manual review; do not change the frozen score. Actual Aesop passage: the relative weight of the dog as antecedent of `He went sadly home` increases from 0.881 to 0.993 because dog is mentioned repeatedly in undecoded source units. The other retained candidate is `nice piece`; the other dog in the story is not independently individuated, and `sadly` remains an unresolved scope dependency. Therefore the conditional path is not a verified answer, and the natural-language benchmark question `Did the dog return home?` remains unknown. The operation-sense gap for return-to-place is not corrected. This is a meaningful ranking change, not a new correct external answer.

## Integrity, learning, cost
68/68 active integrity tests pass (63 inherited, 5 new). The new tests check pre-question preference versus proof, incremental/replay equivalence, native operation competition, source reactivation across missing units without new assertions, and avoidance of antecedent self-reinforcement. On the tested unchanged incremental read, zero units regenerate and zero new graph attempts execute. Adaptive92: 5/6 learning/correction/transfer/retention, 2/2 approved-source acquisitions; Adaptive93: 4/4 acquisition/correction/transfer/retention, zero stale effects, unconditional positives or executed events in the test episodes. Final frozen and adaptive suites rerun after the source-path integration. No retired construction-specific tests reinstated. Net runtime growth: 131 lines over three existing modules. No performance improvement claimed; scoring adds bounded competition work and per-path attention storage. Benchmark timings were collected concurrently and should not be interpreted as comparable speed measurements.

## Remaining issue and next decisive experiment
M100 validates continuous attention for selection, but attention currently does not create missing candidate meanings. Fifteen external units already activate native contracts with no graph candidate; attention cannot choose a candidate that does not exist. Source activation and path scores now share recurrence and weak anchors, but the existing serial providers still construct candidate groups before joint search. Next experiment: inject active native roles and open constraints into the ordinary generation frontier and compose/revise the smallest source-owned semantic fragments incrementally. Use attention to allocate bounded work, not to silently remove alternatives or certify assertions. Measure recovery on unchanged actual external failures and information acquired per correction. Avoid new construction-specific fallback rules.

## Reproduce
```
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/attention100.py evaluation/attention100_replay.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic100_replay.json
PYTHONPATH=. python evaluation/activation98.py evaluation/activation100_replay.json
PYTHONPATH=. python evaluation/adaptive92.py evaluation/adaptive92_replay.json
PYTHONPATH=. python evaluation/adaptive93.py evaluation/adaptive93_replay.json
```
