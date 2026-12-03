# M120 independent evaluation findings

## Final outcome

The original external corpus gains one ambiguous qualified answer: the Moon mantle/material question. Its literal score changes from **9 correct / 2 partial / 13 missed / 1 incorrect** in M119 to **9 / 3 / 12 / 1** in M120. Verified native support remains **6 of 25** positive targets. The result demonstrates improved retention and question access without establishing complete material knowledge or broad prose comprehension.

The six fresh continuous development passages improve from **15 verified, 2 probable, and 3 missed** to **15 verified, 4 probable, and 1 matching partial** out of twenty positive targets. Thus all twenty have an available answer at some evidence level, but five remain qualified. The two new probable answers concern the dog's basket-carrying continuation and destination. The matching partial concerns the epistemically qualified shell material.

| Evaluation component | Exact M119 | M120 |
|---|---:|---:|
| Original external positives: correct / partial / missed / incorrect | 9 / 2 / 13 / 1 | 9 / 3 / 12 / 1 |
| Original external verified support | 6 / 25 | 6 / 25 |
| Inherited M119 authored positives: verified / matching partial / missed | 26 / 2 / 7 | 26 / 2 / 7 |
| Inherited learned-transfer positives verified | 2 / 2 | 2 / 2 |
| Fresh main positives: verified / probable / matching partial / missed | 15 / 2 / 0 / 3 | 15 / 4 / 1 / 0 |
| Fresh lifecycle positives verified | 4 / 4 | 4 / 4 |
| Combined English controls without positive readout | 50 / 50 | 50 / 50 |

The original passages, questions, expected answers, literal grader, and query schedule are unchanged. The existing beaver-purpose string-grading mismatch remains the single incorrect literal grade. The fresh manifest was frozen before baseline execution or inspection of M120 edits, but baseline findings informed implementation; the results are development transfer, not blind accuracy. See [method](PROSE120_METHOD.md), [legacy comparison](prose120_legacy_comparison.json), and [fresh comparison](prose120_fresh_comparison.json).

## What the original-source improvement means

The full Moon sentence now retains the known material relation, illustrated mineral examples, the attached relative material description, and an unresolved nominal member for oxygen atoms. Its outer `most likely` qualification remains an opaque governing native fragment. The original unit has seven retained native alternatives rather than no native graph.

The question `Is the mantle likely made of minerals?` returns `partial_description`, `matches_description=None`, `ambiguous=True`, and `identity_resolved=False`. Its receipt preserves the exact `most likely` versus `likely` comparison and the complete illustrated/restricted material operand. This is useful access to related source meaning, not an unconditional affirmative or a verified material fact. Neither modifier similarity nor an illustrative example becomes an entailment.

External native-graph coverage rises only from **22 to 23 of 42 units**. The seven additional alternatives all belong to that newly retained Moon unit. The original Rabbit's full took/basket/umbrella/wood/baker clause still has no native graph and reports `invalid_kind`; its following bought clause still lacks a graph and reports `missing_reference:living thing`. Shorter named-bearer improvements must not be described as success on those untouched narrative clauses.

## Fresh continuous transfer and lifecycle

The animal passage now gives probable action and destination answers while keeping possession and color verified. The actual native query route also returns probable support, so these are not hidden verified successes lost only by English rendering. The source-owned bag/basket roles and explicit destination remain intact; wrong-actor and wrong-destination controls remain unavailable.

The Mrs. Finch passage already supplied probable action and destination answers in M119 and keeps that evidence level. The exact attributed teacher-permission query already verified in M119 and remains verified; bare child-opening and speaker-opening controls stay unknown. These observations prevent a simple honorific or basic quotation capability from being mistaken for the unresolved full Rabbit problem.

The shell/material passage now retains its native source clause and gives a matching qualified description for the same `likely` wording. The native `composed_of` content remains inside the unknown epistemic modifier, with its relative restriction attached. Bare material, bare relative-state, and wrong-material questions do not gain positive answers.

Fresh source coverage rises from **16 to 17 of 17 units**; actual English-derived native targets rise from **30 to 33 of 33 main questions**. A constructed target may still contain unresolved meaning. The source lifecycle preserves driver/bag identities through replacement and reopening, selects the corrected garden destination and red color, removes stale answers, and persists withdrawal. The eight lifecycle questions are reported separately from the twenty main positive targets.

## Scope, query purity, and review

All fifty unsupported English controls avoid a positive readout, including a matching positive partial description. They comprise 33 inherited controls, thirteen fresh main controls, and four lifecycle controls. **Fifteen still have `query_meaning_open`: twelve inherited, one fresh, and two after source withdrawal.** These are weaker rejection observations than fully interpreted scope controls.

The six manually constructed native controls provide a separate check over material, quotation, and illustration scopes. All six avoid positive readout. All three focal source clauses now have native graphs, compared with two in M119, and all three independent positive facts verify. These manual controls are not additional English comprehension successes. See [native scope audit](native_scope120_m120.json).

The inherited twelve-fixture scope audit still supports its actual-event positive and all twelve independent possession facts. Its eleven scoped controls have no risky English or native positive readout; several still lack source composition, limiting the inference. The seven previously unsafe or degraded readout fixtures retain their outcomes: carefully/nearly/allegedly modified opening, predicted heat meaning, and ambiguous cup color remain unknown; collective and unknown-group locations remain probable. See [scope audit](scope_controls_m120.json) and [readout audit](readout_risks_m120.json).

A read-only review of the modified partial-answer and local-name admission paths found no concrete leakage blocker. Partial restriction alignment keeps outer governors and complete source requirements. Modifier suffix comparison marks uncertainty instead of positive matching. Local name reuse requires an actual discourse-binding receipt to a fresh named participant independently owned by the positive native root. This is a bounded code review plus the sampled controls, not a formal proof of all scope behavior.

All main source text and query schedules remain intact. Questions preserve retained alternatives, and durable entity/claim/event counts remain unchanged. Legacy, fresh/lifecycle, and native-scope runtime hashes match before/after execution and match the final runtime; the inherited scope audit's recorded Python hashes also match. No graph budget was exhausted.

## Regression integration

The final integrated suite passes **305 tests in 169.159 seconds**: 290 pre-existing cases and fifteen new cases. One pre-existing construction-retrieval fixture was adjusted, so the suite should not be described as byte-for-byte unchanged.

The first run exposed a genuine regression in shared-continuation recovery: a typed unresolved object was hidden from its existing role dependency. That behavior was repaired and its original test passes unmodified. The other failure was an obsolete failed-construction fixture: `Knowing your spending can help you prioritize.` now correctly retains a native facilitation parent. Its missing-help target appropriately disappears while prioritize remains an action-learning target.

The retrieval fixture now uses the fluent still-open `Knowing your spending can help you.` All retrieval assertions remain intact: the help construction target causes the relevant explanation to be examined without supplying categories/action holes, with no action definition or event created. A new regression explicitly verifies the successful original construction, remaining learning need, and absence of an unnecessary help target. See `tests_m120_full.log` and the release validation report.

## Residual implementation boundaries

`prose120_remaining.json` preserves the fifteen original miss/partial diagnostic questions, all seven remaining inherited authored misses, and the five fresh qualified answers. It includes actual native targets, answer evidence, relevant source units, current graph/gap observations, and references to full receipts. Parser reasons are evidence of a boundary, not complete causal explanations.

The original twelve literal misses still include the complex dog action/possession/intention chain, stronger return-home semantics, the full attributed Rabbit permission and purchase narrative, inclusion versus classification, and spending/goal/controller chains. Seven inherited authored targets still need licensed collection-member projection, scoped reference continuity, irregular-form evidence, illustration-strength decisions, or contrastive versus temporal/conditional interpretation.

The newly accessible Moon description still needs qualifier meaning and participant refinement. Compound members remain learnable unknowns rather than asserted taxonomies. The external EPA/NOAA/NIST sample from the earlier investigation was not rerun, and no M120 gain is claimed on it.

## Observed timing

| Shared-host workload | M119 seconds | M120 seconds |
|---|---:|---:|
| Read 42 original external units | 7.220 | 7.783 |
| Original external question routes | 12.993 | 16.074 |
| Read 30 inherited authored units | 2.271 | 2.299 |
| Inherited authored question routes | 18.862 | 18.884 |
| Read 17 fresh units | 1.521 | 1.360 |
| Fresh question routes | 21.324 | 16.423 |

These are single-run observations with concurrent audits and regression testing. Question totals include repeated strict, conversational, literal, and native-target routes, and newly constructed native targets add checks. They establish neither a production speedup nor absence of a latency regression. All final receipts are separate from explicitly named `_interim1` integration results.
