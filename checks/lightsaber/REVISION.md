# What broke in Lightsaber Plan 1B

**The reader was losing valid observations when two lessons shared a document.** The same controlled lessons yielded two correct answers as separate documents and no answers when packed together. Both arrangements now produce the same two correct answers. A first role mapping also survives as a conditional interpretation. **Transfer to independent prose is still unproved.** The one new exact answer is recoverable by copying an adjacent phrase.

I used revision 3 of the design and the split first-learning plan where the supplied drafts differ. The controlling provisions are design §§3–5 and Plan 1B L1.2b through L1.5. The [baseline](https://github.com/robosys-labs/cemm/commit/7a747bf0db43a56baee341f379e50416f6e59760), [initial contracts and protocol](https://github.com/robosys-labs/cemm/commit/4b5cbb5154dd4e5e341fae15d157a14e9a5d79ad), [implementation](https://github.com/robosys-labs/cemm/commit/7c5d8475ee9fe77d51888d4e727bdbc6dd90f38a) and [event correction](https://github.com/robosys-labs/cemm/commit/8044cefea5ca13c9fe274886377cb0d8a192f168) are separate revisions.

## Reproductions and repairs

| Plan requirement | Failure | Repair and check |
|---|---|---|
| L1.3 gives each observed field one ID | The writer skipped every occurrence when a parameter block appeared twice. The memory view also indexed a block by document, so one measurement could replace another. | [Learning](../../cemm_lightsaber/learning.py) checks overlapping targets. [Memory](../../cemm_lightsaber/memory.py) replaces one measurement at a time. A shared origin still contributes one family. Ambiguous repeat touches remain unresolved. |
| L1.3 and L1.4 freeze attribution | A replay could reconstruct the prediction without the caller's excluded sources. A late row could share an earlier root. | Freeze exclusions, prior row IDs and origins. Attribute only eligible evidence available at prediction. The self-model counts observations and aggregates competence by family. |
| Design §3 permits provisional abstraction after one example | The reader required multiple examples and variation on both sides before suggesting an omitted role. A first reversed correspondence was also inaccessible. | [Roles](../../cemm_lightsaber/roles.py) indexes observed equalities and argument permutations before a request. Competing assignments can copy either source slot or leave the role independent. An unseen first cue, uncertain equivalence, omitted operand or exhausted budget stays visible. |
| Design §5 binds an actual occurrence | A question word already present as an argument in an unrelated clause could veto a supported mention. | Limit that check to the candidate clause for linked spans. A same-window collision still blocks treating a bound operand as free. |
| Design §4 retains competing causes | During this repair a static alignment replaced the prediction of an intervening event, raising its top weight from 0.718 to 1. | When a measured change for the same key already uses the pair's premises and additional evidence, retain its complete distribution. The [32 orientation and outcome checks](experiments/change.py) reproduce every original field and now also disable each path separately. |

The structural likelihood is provisional. It assigns equal weight to distinct compatible port choices for each clause pair and uses the declared observation noise. The shared family reducer combines independent origins. [The solver projection](../../cemm_lightsaber/induction.py) keeps unresolved mass and distinct source partitions. These weights are uncalibrated. No new vocabulary, word list, teaching document or answer key enters production. A role hypothesis does not earn a competence trial, authorize an action or become an observed fact.

## What changed on identical probes

[Before](revision/before.json) and [after](revision/probes.json) contain ranked values, active roots, offsets, revisions and open obligations. [The intervention code](revision_probe.py) keeps the question fixed.

| Probe | Original | Repaired |
|---|---|---|
| Two complementary observations in a single document | Zero updates, no answers | Two updates, Ali and Eve |
| Same observations split, same family | Two updates, Ali and Eve | Two updates, Ali and Eve |
| One observed shared role, new participants | No estimate | First or second participant as the observed equality changes |
| Same control with a changed first cue | No estimate | Same switch, with a predicate gap |
| Ordinary prose with the observed participant changed | No estimate in either case | Ken then Ola, both tentative |
| Withdrawal | No estimate | No estimate, old revision reproducible |

For the prose control, the first observation says “Nila thanked Jo, Jo served the soup.” The replacement changes the second Jo to Nila. The fixed test reads “Ola thanked Ken, served the tea. Who served the tea?” The estimate follows the replaced evidence. This is an intentionally ambiguous diagnostic of dependence on a lesson. It supplies no independent evidence that either reading is correct.

The original 10 checks produced nine failures. I corrected one new expectation after examining the joint alternatives. Three equally likely programs can produce two different values with odds of two to one when two programs agree. The test checks those masses and agreement with split exposure. On the original reader the final 13 checks gave two passes, nine failures and two errors from a missing alignment view. All 13 pass after the repairs. The [existing development pilot](DEVELOPMENT.md) still shows 12 wins and zero losses on each of its five comparisons, with zero false assertions on 24 foils. The same developer authored those scenarios. The independent Plan 1B pilot remains open.

## The 504 inspected questions

The [source and scorer manifest](composition/protocol.json) is unchanged. All 116 stories and 504 questions were included. There are 462 determinate questions and 42 foils. Each cold probe used an empty seed. The reader only received the story and the question. The evaluator checked validation on the pinned revision. These are exact strings among selected answers. Independent evidence adjudication for the plan's grounded-correctness metric is still outstanding.

| Reader | Questions with candidates | Selected | Exact | Wrong | Foil errors |
|---|---:|---:|---:|---:|---:|
| [Previous release](roles/audit.json) | 157 | 7 | 5 | 2 | 0 |
| [Repaired](revision/audit.json) | 158 | 8 | 6 | 2 | 0 |
| [Whole adjacent phrase control](roles/positions.json) | — | 12 | 7 | 5 | 0 |

The exact-answer rate is 6/462. H08 recovered “Coach Diaz” with the source span at offsets 0–94. Masking the other mention at 334–344 removes it. A matched unrelated edit preserves it. The local whole-phrase control also gets it. H36 gained an incorrect tentative “and” with a boundary gap. Both changes remain in the [versioned differences](revision/deltas.json). The disabled arm inside the audit is the older reader without any shared roles. It scores two exact answers and is distinct from the previous release.

[The prior-story run](revision/exposure.json) feeds only the previous stories in each panel, in order, with no questions or labels in the teaching history. Panels restart independently. The first story lacks one prior document and the first two lack two, so each row compares against the cold reader on precisely the same eligible questions.

| Earlier stories | Questions | Candidates | Estimates changed | Exact before | Exact after | Answers changed |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 504 | 158 | 0 | 6 | 6 | 0 |
| 1 | 491 | 179 | 28 | 6 | 6 | 0 |
| 2 | 478 | 186 | 44 | 6 | 6 | 0 |

None of the changed estimates became exact. Unrelated earlier stories may offer no useful lesson for the next question. This test establishes zero measured net gain in this setting. It cannot estimate conditional accuracy when no valid event transfer was observed.

## The remaining obstruction

[Source-only traces](revision/trace.json) show zero learned omissions inside a single story. In each prior-story condition, 114 proposed alternatives came from [three sites](revision/sites.json). One site in story 47 generated 90 alternatives on “he” with an open predicate and an exhausted search budget. Two sites in story 48 generated 12 each on “and” with an open predicate. Repeated text proposed a boundary but failed to establish the requested relation. No positional control was beaten by a new event transfer.

The [graph run](revision/synthesis.json) found 28 partial explanations and zero forward predictions. At four times the work it found 180 explanations, one inverse candidate and zero forward predictions. Searches were incomplete for 69 and 44 stories respectively. The [four-way diagnosis](revision/fourway.json) scored 6 exact unassisted, 7 with the scene supplied, 4 with the question interpretation supplied and 203 with both supplied. The last three are assisted measurements. The two representations still rarely agree on a usable relation and its operands. This is upstream of answer ranking. The current implementation covers local binary alignments. General recursive discovery over alternative clause and event structures is still open.

## Verification

The [regression record](revision/regression.json) pins the test inventories, inputs and source hashes. All 979 previous tests and 13 additions passed. The separate 1,440 order and noise interventions passed. The legacy role sample remained 123/123 and the 240-question funnel remained 26 without a plan, 166 without execution, 12 failed audits, 7 hypotheses, 8 unresolved and 21 supported. EM stayed at 0.0417 and F1 at 0.0547. An isolated wheel reproduced the packed observations, correction, withdrawal, replay, role switch and inverse alignment.

Run from the repository root with assertions enabled.

```sh
export PYTHONHASHSEED=42 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m unittest -v checks.lightsaber.contract_revision
python3 -B -m checks.lightsaber.run 1b
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
for suite in checks tests acceptance; do python3 -B -m unittest discover -s "$suite"; done
python3 -B -m checks.lightsaber.contract_transfer
python3 -B -m checks.lightsaber.verify_development
for m in revision_probe exposure_eval roles_eval role_trace experiments.role_positions fourway synthesis_eval discourse composition_eval discovery_eval change_eval recurrence_eval correspondence_eval; do
    python3 -B -m "checks.lightsaber.$m" --verify
done
python3 -B -m checks.lightsaber.exposure_eval --sites --verify
for m in change displacement identity incidental opportunities partial participants preceding recurrence arithmetic frontier scoring one_two reachability reserved; do
    python3 -B -m "checks.lightsaber.experiments.$m"
done
for m in first last left right copy; do python3 -B -m checks.lightsaber.experiments.position "$m"; done
python3 -B evaluation/funnel.py --roles --out /tmp/roles.json
python3 -B evaluation/funnel.py --n 240 --out /tmp/funnel.json
```
