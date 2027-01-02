# Lightsaber · entity and property identity

**All four previous false changes lost their preference for a write. No independent question gained an answer.** The reader transferred an event to new participants and a newly worded starting state in the controlled experiments. No such transfer was observed across the 504 questions.

## What changed

The previous reader bound a report's outermost word to the predicted value. That gave an accidental word match the same evidential force as an identified property. It also required literal agreement on the target name, initial field and action pattern.

[Continuity](../../cemm_lightsaber/continuity.py) builds possible identities from source observations before forecasting.

- Two descriptions can refer to one participant when they agree on distinct properties with different fillers in four separate observations. Each must be the other's only compatible partner. A conflicting value, another matching partner or copied observations leave the identification open. The link stays inside its original passage.
- The existing role correspondence solver can relate two observation forms, including reversed roles, across varying assignments. These equations can align starting properties, later measurements or binary actions. Each application retains the supporting observations.
- Two earlier actions with different participants and different results can teach the reader to use the output wording as the next initial field. They must agree on the predicted role. The learner aligns the ordered roles in the actions and permits variation only where a change in surrounding material was observed. Each interval with variation must retain a common part. This preserves stable distinctions while handling, for example, an unfamiliar modifier.

[Transition inference](../../cemm_lightsaber/transitions.py) now compares all possible value spans left by a fixed target and a nonempty observation cue. A prior equation or the original field can identify an anchored cut. Otherwise the reader averages the likelihoods over competing cuts before applying the family factor. The cuts of one report contribute a single observation. An unresolved reading cannot introduce a new constant as if the report had supplied an unambiguous label.

The model uses uniform weights over otherwise indistinguishable cuts. For example, if four cuts are possible and one predicts the observed word, with three possible outcomes and noise 0.1, the write receives likelihood 0.2583. An unrelated report receives 0.3333. The old calculation counted the matching cut alone and assigned 0.9333. These weights remain uncalibrated. A unique identity hypothesis, a shared field and a likely operation are still revisable. No inferred effect writes a fact into the observation ledger.

## Controlled transfer

In the [prose control](identity/controls.json), the initial reports describe where a crate and a chest stood. Their destinations later appear as subjects of reports describing what the destinations received. The new episode begins with London receiving a parcel. Omar then sends it to Nairobi. Before reading the final location, the reader predicts **Nairobi** with weight 0.7551. The same forecast holds when the two earlier actions and the new action each use a different modifier. Disabling the learned relation between the earlier reports removes the prediction.

In a separate test the first probe supplied no evidence that Ema and the musician were the same participant. The reader correctly lacked that link. That version remains a negative control. The paired positive case supplies identifying observations before the action. Name collisions, copied evidence, conflicting descriptions, a late link and another document cannot substitute for that evidence.

The [64 controlled variants](identity/variants.json) reorder roles and episodes and change the token alphabet. The first 32 transfer trials predict the observed outcome. The other 32 deliberately change the withheld result while preserving the input. All 32 therefore start with the same incorrect prediction. Observing the contradiction lowers the write weight from 0.886 to 0.433 and makes the unrelated explanation more likely. Withdrawing a necessary source removes the prediction. These are paired mechanism checks, excluded from the independent scores.

## Review of earlier false changes

The [paired audit](identity/audit.json) matches all 58 prior comparisons by their original passage offsets. No comparison disappeared. The targets and measured words for the four reviewed changes stayed the same.

| MC160 | Proposed change | Possible readings | Current write weight | Unrelated weight | Preferred interpretation |
|---|---|---:|---:|---:|---|
| 17 | bowl → water | 4 | 0.413 | 0.533 | Unrelated |
| 26 | All → Shelly | 9 | 0.294 | 0.588 | Unrelated |
| 35 | Joe → He | 8 | 0.285 | 0.650 | Unrelated |
| 45 | He → house | 3 | 0.476 | 0.476 | Unresolved |

One prior persistence comparison now favors an unrelated observation. The 53 previously unrelated comparisons stayed unrelated. One of those now selects a longer span across a literal escaped line separator in the source. The audit records both extents. This remains a segmentation error. The changes above establish reduced false attribution on known examples. They do not establish that the reader knows the intended meanings of all four passages.

## Independent results

| Panel | Questions | Stories | Event comparisons | Reused events | Candidates | Answered | Exact |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 16 | 0 | 0 | 10 | 0 | 0 |
| Prose holdout | 200 | 40 | 0 | 0 | 43 | 0 | 0 |
| MC160 open | 240 | 60 | 58 | 0 | 102 | 3 | 2 |
| Total | 504 | 116 | 58 | 0 | 155 | 3 | 2 |

The [protocol](identity/protocol.json) uses the [unchanged manifests and lessons](composition/protocol.json). The 116 passage journals were replayed and withdrawn. Each event forecast was independently reconstructed from the original text ending at the action. Every question was evaluated cold with and without transition projection. Distributions, estimates and answers matched the preceding run. The historical two-document run again gave two answers, both exact. The legacy role and SQuAD funnel was unchanged.

Only seven of the 32 previously proposed state pairs retained compatible fields. A repeated fragment at a value boundary no longer suffices when the rest of the cues conflict. These seven remain conditional. For instance a list of things someone likes can vary the object without replacing a state.

A separate [opportunity check](identity/opportunities.json) passed earlier passage traces forward in panel order, without any questions or labels. Neither the 58 measured events nor the 162 pending event candidates repeated a previous measured action pattern. The role alignment and varying-context mechanisms also found no transferable pair. This is a limitation of the reader's current extraction. It still needs recognizable participant roles and overlap between observations. It does not establish that the passages contain no recurring actions. There were no eligible independent predictions from which to estimate accuracy.

## Verification

[Regression evidence](identity/regression.json) records the test results, historical comparisons, hashes, frozen controls and implementation revisions. The [atomic suite](contract_identity.py) covers source scope, competing measurements, transfer, intervention on outcomes, contradiction and replay. The [prior evidence](change/audit.json) is preserved. The paired scorer checks the original labels on all four previous writes and exposes any changed segmentation elsewhere.

```sh
export PYTHONHASHSEED=42
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.experiments.identity
python3 -B -m checks.lightsaber.experiments.opportunities
python3 -B -m checks.lightsaber.change_eval --verify
python3 -B -m checks.lightsaber.discovery_eval --verify
python3 -B -m checks.lightsaber.composition_eval --verify
for suite in checks tests acceptance
do
  python3 -B -m unittest discover -s "$suite"
done
```
