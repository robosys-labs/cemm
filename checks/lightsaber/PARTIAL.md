# Lightsaber · partial observations and implicit outcomes

**The reader changed its candidate distributions on 72 of 504 independent questions. Final answers stayed unchanged.** Earlier observations of different material influenced 12 questions. All three published answers still came from direct binding, with two exact answers and one error. The independent passages supplied no usable implicit event updates.

## Independent evidence

The [evaluation plan](partial/protocol.json) and [atomic controls](contract_partial.py) were committed before the implementation. The [source and lesson hashes](composition/protocol.json) and exact scoring are unchanged. These are repeated development panels. Outputs were inspected during development.

| Empty reader | Questions | Previous candidates | Current candidates | Prior material affected distribution | Answered | Exact |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 3 | 10 | 0 | 0 | 0 |
| Prose holdout | 200 | 19 | 43 | 2 | 0 | 0 |
| MC160 open | 240 | 70 | 102 | 10 | 3 | 2 |
| Total | 504 | 92 | 155 | 12 | 3 | 2 |

The [cold run](partial/cold.json) uses only the original passage and question. A fresh reader per question in the [audit](partial/audit.json) reproduced the scores. Disabling both additions reproduced every previous answer and estimate. Disabling just transfer of widths from earlier occurrences changed the candidate set or weights in 12 cases. These interventions overlap. They must not be added together.

Of 462 determinate questions, 459 remained open. All 42 designated unknowns were withheld. There were 145 additional unique conditional estimates and seven ties. One conditional estimate matched the reference. The correct string was present anywhere in the candidate set on three questions before and after this change. None of the 63 newly covered questions gained a correct candidate. The wrong published answer still used a pronoun as the referent. The [historical exposure](partial/replay.json) answered two, both exact. No teaching material was changed.

### What was learned from the sources

The [boundary model](../../cemm_lightsaber/boundaries.py) considers competing spans next to a cue. It predicts how much of a proposed operand will recur in a different context. A later, uniquely located overlap in the next eligible window measures its extent. A restatement with the same adjacent cue cannot supply this evidence. The measured span can refine its original interpretation retrospectively. Forward predictions use only completed earlier pairs with disjoint operand vocabularies. Unexplained residuals remain open.

Across 116 separately ingested and replayed stories, 113 supplied 1,554 informative span observations. These are correlated alternative cuts. They are neither independent trials nor acquired word meanings. A source family contributes one fractional count to a symmetric Dirichlet model. Active evidence is reprojected after correction or withdrawal. Each of the 116 journals was replayed and then its source withdrawn. No observations or event updates survived withdrawal.

Only **29** cases in 16 stories supplied both an earlier update and a measurable later transfer. All were in MC160. Each forecast was recomputed using only evidence ending before the target began. The reader predicted 16 widths correctly, 11 incorrectly and tied twice. A uniform choice would average 9.26 exact widths. Always selecting one token would get **20**. The initial fixed-program likelihood lost 5.01 natural log units to uniform. After reviewing the overconfidence, the family-weighted predictive model gained 3.87, averaging 0.134 per measured case. This comparison is conditional on a span recurring. It does not establish a general advantage over simple segmentation.

### What was learned about events

The [frontier](../../cemm_lightsaber/induction.py) aligns observations sharing one endpoint and checks the other next to the cue. Independently varying pairs must reproduce the orientation. A competing assignment can invalidate it. Before processing the event outcome, the reader freezes the supported relationship between observation frames. A later observation in the second frame can then distinguish programs for the first, even if the first relation is never restated. The [learning loop](../../cemm_lightsaber/learning.py) stores the calibration addresses, forecast and actual measurement separately. This is conditional predictive evidence within the assumed frame model. Two agreeing examples cannot establish causality or universal synonymy.

In the opaque control, the weight of the second argument increased from 1/3 to 0.9048 after an independently aligned observation. Replacing only the outcome changed the prediction on different participants from `a6` to `a5`. Withdrawing the source reopened it. Copies, crossed assignments, contradictory observations, a late calibration and an unrelated target supplied no such credit. The [32 controlled variations](partial/symmetry.json) all produced the expected result both inline and after ingestion. Removing indirect observation eliminated the answer each time. These are synthetic mechanism tests, excluded from the 504.

Across the independent stories the reader proposed 3,505 possible event sites. One direct outcome candidate failed to distinguish a program. No alternative observation frame met the alignment and timing conditions for an indirect measurement. **Zero event updates** resulted. Repeated spans can inform boundaries, but the reader still lacks sufficient evidence to connect most differently worded observations to the same participants and state.

## Reproduction

[Regression evidence](partial/regression.json) includes hashes, timings and paired results. All 126 Lightsaber and 780 legacy tests passed. The 168 earlier controlled records, 20 composition cases and 10 confirmation cases matched. The legacy Sapiens funnel stayed at 123/123 roles, EM 0.0417 and F1 0.0547. A second audit with a different Python hash seed reproduced every trace.

The [audit script](discovery_eval.py) records each question in panel order under `assignments`. Each row contains the story ID followed by indicators for distribution change with both additions disabled, change with earlier width transfer disabled, and final answer change. Candidate traces use zero-based panel indices. The `forecasts` rows retain evidence offsets, predicted and observed widths, domain size and score.

```sh
export PYTHONHASHSEED=42
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.experiments.partial
python3 -B -m checks.lightsaber.composition_eval --verify
python3 -B -m checks.lightsaber.discovery_eval --verify
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.discourse --verify
python3 -B -m checks.lightsaber.contract_transfer
for suite in checks tests acceptance
do
  python3 -B -m unittest discover -v -s "$suite" || exit 1
done
```

The [previous checkpoint](DISCOVERY.md) preserves the earlier evidence and scope. Use the current verification commands above for this revision.
