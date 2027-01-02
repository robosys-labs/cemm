# What Lightsaber learned from one observed role

**One observed binding can change a later prediction. Independent prose still shows zero additional correct answers.** The reader proposed one more exact phrase on the 504 inspected questions. That phrase was available in the target passage alone. Plan 1B remains open for independent transfer.

The [prior reader](https://github.com/robosys-labs/cemm/commit/383b9015b4e4f9ccfdd2c7bc68bc9a1187e736db), [controls](https://github.com/robosys-labs/cemm/commit/452b3bb773599a10391870e37b12b13f047a1142) and [implementation](https://github.com/robosys-labs/cemm/commit/048d16714191b58bf1329cfe5da0bb1eb0daef70) are separate. The [protocol](context/protocol.json) uses revision 3 of the supplied design and the split learning plan. These are development measurements. Neither the original lessons nor any questions, answer keys, scoring functions or work budgets in the [panel manifest](composition/protocol.json) changed.

## Two missing operations

1. The existing partitions already contained the middle interval. The reader treated it as a relation and could return only an outer operand. [Role binding](../../cemm_lightsaber/roles.py) can now resolve the interval between two fixed spans of one occurrence. A single free variable in place can produce a complete binding. Displacement, additional constraints, uncertain form, inferred equivalence and incomplete search stay on the affected alternative. The code uses character overlap to rank approximate candidates. It supplies no evidence of semantic equivalence. An earlier alignment can also link forms with no shared spelling.
2. A later observation could reuse an outer participant and an interior operand of an earlier clause. The old binary representation lost that joint mapping. [Memory](../../cemm_lightsaber/memory.py) derives possible mappings from live, ordered observations in one scope. A new site can instantiate them before a question or outcome arrives. The [learning code](../../cemm_lightsaber/learning.py) compares assignments and an independent alternative using the existing family reducer. A measured outside value weakens the mapping. Missing feedback leaves it alone. Correction or withdrawal rebuilds the affected evidence. The [reader](../../cemm_lightsaber/facade.py) also keeps identical repeated observations from looking like intervening changes.

This is a bounded structural assumption. The two cues must surround a middle interval, and one end must recur with it in the observed description. The reader derives the cues, direction and spans from text. It has no list of verbs, names, question words or answers. A correspondence stays conditional. Its **uncalibrated** weight describes a choice among offered assignments, conditional on the proposed segmentation. It does not measure the probability that the segmentation, the relation or an event is real. Reading a hypothesis earns no observation, competence trial or action permission.

## Evidence interventions

The [12 tests](contract_context.py) produced ten failures and two missing-interface errors on the previous revision. All 12 now pass. I corrected an initial test expectation that would have discarded a directly observed value. The final control preserves observation priority and tests the effect of a contrary measurement on a separate fresh prediction.

In the [prose control](context/controls.json), Ida tosses a rope to Kofi. Changing only who is observed catching the rope switches the estimated catcher of a new scarf from Ted to Una. Removing the example removes the estimate. Restoring the earlier journal restores Ted. No participant in the target is shared with the lesson.

The [intervention run](context/transfer.json) also varies source order, report order, alphabet and repeated same-family evidence. The estimates followed the observed role in **32/32** trials. Always taking the first participant got 16 and always taking the last got 16. Disabling the projection removed the estimate in every trial. Zero of these estimates became selected assertions. Those 32 variants test one mechanism and supply no independent family count.

## Frozen questions

There are 116 stories, 462 determinate questions and 42 foils. Each row with prior stories uses only the preceding texts in the same panel. Panels restart independently. No question or answer enters history. Each estimate is graded separately from the selected value. The first two rows compare releases. Each history row compares against the current cold reader on exactly its eligible questions.

| Reader | Questions | Candidates | Selected | Exact | Wrong | False foil assertions |
|---|---:|---:|---:|---:|---:|---:|
| [Previous, empty](revision/audit.json) | 504 | 158 | 8 | 6 | 2 | 0 |
| [Current, empty](context/audit.json) | 504 | 160 | 8 | 6 | 2 | 0 |
| [One previous story](context/exposure.json) | 491 | 180 | 8 | 6 | 2 | 0 |
| Two previous stories | 478 | 187 | 8 | 6 | 2 | 0 |

The reader could not map 344 questions to a request. It selected 8/462 determinate answers, with exact text on 6/462. Both existing errors remain. H21 returned “Nguyen” for “Mr. Nguyen” and mc160.test.50 returned “It” for “fishing pole”. The evaluator checked validation against each pinned revision. Independent review of the evidence is still needed to calculate grounded correctness.

[Before](context/before.json) and [after](context/paired.json) trace every changed cold result, with offsets, roots and open dependencies. Ten estimates changed. Exact estimates rose from 7/151 to 8/154, with one gain and no loss. Prior stories changed 27 and 42 estimates respectively, with zero new exact estimates and zero selected answers changed.

| Probe | Prior reader | Current reader | What the evidence shows |
|---|---|---|---|
| The Long Walk, question 2 | No cold estimate. With the previous story it proposed “Grandpa carried the milk”. | “the milk” with or without history | The source occupies offsets 109 through 116. Order, extra words and form remain unresolved. A two-sided copy control ties “carried the” with “the milk”. |
| H32, question 5 | No estimate | “kite” | The question asks about a prize. A matching fragment supplies no evidence of a prize. This is a new bad estimate on a foil. |

No estimate gain fell outside the tied copy sets. The [whole adjacent phrase control](roles/positions.json) still gets 7 exact and 5 wrong. All five event position comparisons had zero eligible event answers. The [four-way experiment](context/fourway.json) yielded 6 exact unaided, 7 with the scene supplied, 4 with the request supplied and 203 with both supplied. The assisted results expose the gap in constructing compatible meanings for source and request.

## Why prior stories have so little effect

The [source-only scan](context/transfer.json) produced 0, 5 and 6 candidate reports with zero, one and two earlier stories respectively. Just one proposal in each nonempty history had a distribution within budget. None had a subsequent observation with a matching cue and at least one shared operand. Missing feedback supplies no credit or penalty.

As a follow-up diagnostic, [every earlier story](context/history.json) served separately as a single possible lesson in manifest order. The projection produced candidates on 41 of 2,670 within-panel pairs. None of the 4,000 cross-panel pairs activated. Eight lessons produced 80 proposals at 54 sites in 28 target stories. Each proposal was reproduced from a prefix with the later statements physically removed. The comparison used the same fixed target windows and the same search cap. The reader saw no questions or answers during the scan. The evaluator kept every pair.

| Proposed report | Proposals | With assignment weights | Comparable later clause | Exact later pair |
|---|---:|---:|---:|---:|
| Literal span of the source occurrence | 31 | 5 | 7 | 0 |
| New combination | 49 | 14 | 0 | 0 |

All seven opportunities for comparison came from mc160.test.3, where a later sentence repeated the beginning of a longer one. Sharing a cue and operand does not establish event identity. These seven are opportunities for inspection, not seven independently adjudicated errors. Accuracy for the 49 new combinations is undefined.

One false correspondence is visible in mc160.test.47 → 48. A pattern inferred from two descriptions of listening projected “sat and” onto a passage about having no idea where the day was going. Both matched the same surrounding words. The assignment had weight 0.95 despite the unsupported interpretation. The unresolved correspondence kept it out of selected answers. A useful next test needs an independently observed consequence that discriminates a reused event role from a coincidental span or a repeated description. Increasing this score cannot supply that evidence.

## Reproduction

The [verification record](context/regression.json) includes test inventories, code and data hashes, the five event controls and the wheel. All 992 prior tests and 12 additions passed. The separate 1,440 order and noise variants passed. The pre-existing authored pilot retained 12 net wins in each of five comparisons and zero errors on 24 foils. This leaves the independently authored pilot open.

Legacy results were byte-identical. Role decoding remained 123/123. The 240-question funnel retained 26 without a plan, 166 with no execution, 12 failing the audit, 7 hypotheses, 8 unresolved and 21 supported. EM was 0.0417 and F1 was 0.0547. An isolated wheel reproduced packed lessons, correction, withdrawal, replay, the interior interval and the role switch.

Use the [full previous command list](REVISION.md#verification) and these additional runs from the checkout root with assertions enabled. Historical data remain in place. [Sparse changes](context/deltas.json) pin both the complete earlier and current results. To reproduce the earlier trace, run the current context_pairs.py by absolute path with the previous checkout on PYTHONPATH and the flags --before --verify.

```sh
export PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest -v checks.lightsaber.contract_context
python3 -B -m checks.lightsaber.context_eval --verify
python3 -B -m checks.lightsaber.context_pairs --verify
python3 -B -m checks.lightsaber.context_history --verify
```
