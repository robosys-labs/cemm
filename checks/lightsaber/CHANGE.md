# Lightsaber · learning from reports with different wording

**The controlled event transfers worked. The 504 questions yielded no verified reuse of an event.** Replaying the story only up to the action reproduced each of 58 forecasts. Four subsequent observations favored writing a new value. On inspection, none established a change to one property of one entity.

## What the reader learned in the controls

One [controlled source](change/controls.json) describes a parcel in a locker, Dana moving the parcel to storage, and storage now holding the parcel. An empty reader with no vocabulary lessons learned a conditional effect. Applied to a ledger that Eli moved from a drawer to reception, its leading estimate was reception with weight 0.7551. The unrelated-report alternative retained 0.2041, Eli and drawer each retained 0.0204. The estimate stayed conditional because the reader could not independently verify the common field.

The [atomic tests](contract_change.py) also change just the observation following the action. On fresh participants the preferred value flips between a new argument and the old state. In the binary example the favored program rises from 0.3333 to 0.7179. An unseen value outside the original program outputs can propose an additional argument for a later case with the same initial state and operation. The proposing observation earns no credit for that argument. A second observation on another target can distinguish it. In that control its weight rises from 0.25 to 0.7551. Withdrawing the first source removes that prediction.

In [32 orientation and outcome combinations](change/symmetry.json), all forecasts, inline estimates and persisted estimates matched the controlled target. Disabling the transition projection changed 24 estimates. In the other eight the old state was already the default answer to the original wording. Withdrawal restored the disabled estimate in all 32. All remained open for validation. These related synthetic cases test the mechanism only.

## Independent passages

The [protocol](change/protocol.json) and initial controls preceded the implementation. The original [panel hashes, historical lessons and scoring](composition/protocol.json) are unchanged. These are repeated development panels. Source structures were inspected during development. No new teaching document, question text or answer label entered learning.

| Panel | Questions | Stories | Event comparisons | Favored a write | Reused events | Candidates | Answered | Exact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 16 | 0 | 0 | 0 | 10 | 0 | 0 |
| Prose holdout | 200 | 40 | 0 | 0 | 0 | 43 | 0 | 0 |
| MC160 open | 240 | 60 | 58 | 4 | 0 | 102 | 3 | 2 |
| Total | 504 | 116 | 58 | 4 | 0 | 155 | 3 | 2 |

The [paired audit](change/audit.json) tested a fresh empty reader on each question with the new projection enabled and disabled. Candidate sets, weights, estimates and answers were unchanged in all 504 comparisons. Of 462 determinate questions, 459 stayed open. All 42 unknowns were withheld. The [cold scores](partial/cold.json) and [historical two-document run](partial/replay.json) reproduced the preceding files byte for byte. The latter answered two, both exact.

Each distinct passage was also ingested once in isolation, replayed and withdrawn. Twenty-four stories covering 96 questions supplied event comparisons. All 58 changed program weights, 53 favored an unrelated observation, one favored persistence and four favored copying an argument. The prior calibrated observation path produced zero updates. Among the 58 comparisons and 162 pending event hypotheses, none reused an earlier program with different participants. There were zero eligible forward transfer trials, so an independent event prediction accuracy cannot be estimated.

### Review of all four proposed writes

| MC160 story | Proposed change | Why the passage does not support it |
|---|---|---|
| 17 | bowl → water | Putting peas in a bowl, washing hands and filling a pot concern different objects. |
| 26 | All → Shelly | A repeated reference to home links a need, an adoption and a trip. No single state takes those values. |
| 35 | Joe → He | The text changes the referring expression for a person playing with toys. |
| 45 | He → house | The text compares a color to snow and later describes a dog's house. |

Separately, 17 stories yielded 32 pairs of reports, including 27 with different fields under the original exact wording representation and 25 with different values. These sets overlap. The sun disappearing and returning is a plausible change. A list of things covered by snow also varies a value. The reader cannot reliably separate these situations. Three untested successor estimates remained at the ends of stories. None had an observed later outcome or supplied evidence for an action.

## How it works

[Transition inference](../../cemm_lightsaber/transitions.py) derives its state from active, positive, learnable source attestations. It uses the existing addressed partitions, typed sites, read and write programs, family factors, solver and replay validation. Stored sources are processed in journal order. Inline evidence is temporary. Corrections and withdrawals rebuild dependent predictions from live observations.

* Two reports can share a key and a cue fragment next to the observed value while intervening wording varies. The model learns conditional persistence and possible successors from distinct targets. It assigns no cause to this pair.
* A separate intervening mention of a key can supply an action site without repeating the old value. The reader freezes role positions, literal context, program outputs and earlier evidence before the next mention. It permits either orientation of the later report. Truncated event windows, repeated ambiguous anchors, self-copies and unfinished program pages supply no event credit.
* Read and write programs predict a value. The unrelated alternative distributes mass uniformly over distinct predicted values plus one escape category. A different outcome remains evidence against the current programs. Only completed earlier trials on disjoint targets and event arguments can inform a fresh forecast. One family contributes an average log likelihood over distinct measurements. The weights are uncalibrated.
* A learned report orientation can be used to ask about the same effect. The [reader](../../cemm_lightsaber/facade.py) exposes conditional alternatives with source witnesses and open alignment and effect dependencies. These estimates never authorize an external action or become evidence for their own learning.

The current search considers a contiguous key at a report edge, one atomic value at the other edge and peripheral event arguments. Interior action context must still match for transfer. There is no language-specific word list or synonym table. The independent failure shows the remaining gap in establishing that two mentions denote the same participant and measure the same property across changes in wording and reference.

## Reproduction

[Regression evidence](change/regression.json) includes source digests, initial failures, timings and the paired legacy funnel. All 137 Lightsaber and 780 legacy tests passed. The 168 earlier pilot records, 20 composition and 10 confirmation cases, 32 indirect controls and 1,440 native order and noise cases passed. The first prior audit check flagged a three-line move of `_bind`. Only its two line numbers changed in the previous audit. Its digest and all readings matched. The legacy Sapiens funnel remained at 123/123 role triples, EM 0.0417 and F1 0.0547.

The [audit script](change_eval.py) stores assignments in panel order as story ID, projection digest, distribution change, event path, answer, estimate and exact match. Offsets in the event records index the original passage. The frozen forecast is reconstructed independently by cutting the text at the end of each proposed action.

```sh
export PYTHONHASHSEED=42
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.experiments.change
python3 -B -m checks.lightsaber.change_eval --verify
python3 -B -m checks.lightsaber.discovery_eval --verify
python3 -B -m checks.lightsaber.composition_eval --verify
for suite in checks tests acceptance
do
  python3 -B -m unittest discover -s "$suite"
done
```
