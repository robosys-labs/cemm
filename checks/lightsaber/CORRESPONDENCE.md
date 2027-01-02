# Lightsaber · testing event correspondences against chance

**Incorrect next-window role predictions fell from 416 to 8. Correct predictions stayed at one. No independent answer benefited from a learned event.** The change improves the reader's decisions about when to use a correspondence. It did not establish independent transfer beyond position.

## What went wrong

In MC160 story 0 the reader used a repeated word in the first two windows to select a report position. It then treated the very same word match as support for transferring that position. Three scattered shared tokens in the next action were enough to predict “loves” at a specific position after a four-word flank. The next window did not contain that flank. The old update left the proposal's relative weight unchanged.

The [native trace](correspondence/trace.json) records the original source offsets, program alternatives, ranks, open dependencies, code snapshots, replay and withdrawal. All three examples use root `r`, family `f`, graph revision 2 and document revision 1. Intervals are half-open.

| MC160 story | Earlier action → report | New action → report | Conditional preference | With accidental overlap | Observation |
|---|---|---|---|---|---|
| 0 | 0–45 → 47–98 | 141–181 → 183–218 | loves 0.755 | unrelated 0.873 | Required flank missing |
| 0 | 384–432 → 434–528 | 530–600 → 602–647 | wanted 0.718 | wanted 0.717 | told |
| 24 | 148–173 → 176–203 | 206–228 → 231–248 | guitar 0.718 | guitar 0.558 | guitar |

The first divergence was in [forecast selection](../../cemm_lightsaber/recurrence.py). The reader had calculated how well the operand fitted an already selected report slot. It had no separate comparison for the possibility that the old action and the new one shared incidental wording. Of the 416 old errors, 357 missed the predicted flank and 59 found the slot but missed its value.

## The repair

The same addressed events, family factors, program search and solver now feed two distinct quantities. `Forecast.prior` is the conditional program fit. For an unanchored role, `Forecast.comparison.weights` also accounts for the search that found it. Alternatives remain inspectable even when an unrelated continuation is preferred.

1. Count the distinct sides of source operands that recur independently in a following window. Count each search once before the new action arrives. Repeated deliveries of the same action and report cannot supply extra observations.
2. For the proposed substitution, find runs of preserved order contiguous with the operand. An isolated shared token supplies no ordering information. For a run of length `k` in a window of length `n`, compute its probability at a given start under sampling without replacement from that window's token multiset. Multiply by `n − k + 1` and cap at one. This bounds the chance of at least one matching run under that shuffle model.
3. Let `u` denote the conditional weight of the unrelated program, `M` the search count, `p` the smallest run bound, `K` the size of the role outcome domain and `e` the observation noise. Add `u × ((1 − e)K + e) × M × p` to the unrelated alternative and normalize. The middle factor gives an accidental echo the same single-trial advantage as the fitted operand. Thus the first echo alone cannot distinguish the two explanations. Further independent assignments can change that comparison. The model also compares earlier context alignments used for a second participant against chance.
4. Reuse the existing observation update when the next window breaks the predicted flank. That is a failed continuation prediction. A property that was never measured still receives no contrary observation. A prediction cannot write a fact or authorize an effect.

This is a modeling choice with uncalibrated weights. A shuffle breaks ordinary phrase structure, so a familiar phrase can still look unusually informative. The second row above shows this failure. A larger search space can also make one-example transfer harder. No vocabulary, benchmark identifiers, labeled answers or teaching documents enter the implementation.

## Isolating the cause

The [fixed comparison](correspondence/incidental.json) recovers all 417 former preferences using the same operands, report positions, evidence and conditional program weights. Applying only the competing explanation displaces 409 errors, retains seven errors and retains the single hit. This isolates the effect before changing the ranking or adding feedback.

The full [paired replay](correspondence/paired.json) compares by action, report, evidence spans, flank and offset. It retains 468 comparisons in each version. Of the old errors, 281 are now unresolved, 128 lost their original place in the ranking and seven remain wrong. One newly selected alternative is wrong. **No earlier error became a correct prediction.**

| Isolated passages | Before | After |
|---|---:|---:|
| Role comparisons | 468 | 468 |
| Preferred predictions | 417 | 9 |
| Incorrect | 416 | 8 |
| Correct | 1 | 1 |
| No preferred prediction | 51 | 459 |
| Correct beyond all positional controls | 0 | 0 |

The decrease of 98.1% in incorrect calls comes with a decrease in coverage from 89.1% to 1.9% of comparisons. On the nine preferred cases, the first word, last word and the left-relative position each produced one match. Right-relative copying and copying the earlier report word produced zero. Two different cases were recoverable by at least one control. The reader's “guitar” match was one of them. Over all 468 new comparisons, copying the earlier report value produced 11 matches and copying the first word produced nine. These controls receive the same proposed output position and surrounding flank.

A retrospective [opportunity check](correspondence_eval.py) also relaxed the alignment ranking. Among fresh single-word fillers that fit the old report channel, only one matching source–target pair shared an adjacent ordered run of two or more tokens. A positional control got it right. Three matches beyond position shared only one adjacent token, and 53 shared none adjacent to the argument. These are candidate alignments, not verified semantic events. This is a limitation of the current window and operand representation.

## Independent questions

The [frozen protocol](correspondence/protocol.json) uses the unchanged 116 passages and all 504 questions. The panels were previously inspected. No labels or questions were supplied during learning. The [full audit](correspondence/audit.json) verifies source-prefix reconstruction, removal of earlier observations, journal replay and withdrawal. The [original audit](recurrence/audit.json) was verified on its own checkout and remains pinned by digest. The updated verification command compares the current forecasts with the new record.

| Panel | Questions | Candidates | Answered | Exact | Answers gained through events |
|---|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 10 | 0 | 0 | 0 |
| Prose holdout | 200 | 43 | 0 | 0 | 0 |
| MC160 open | 240 | 102 | 3 | 2 | 0 |
| **Total** | **504** | **155** | **3** | **2** | **0** |

There were 462 determinate items and 42 foils. No foil was answered. Disabling recurrence changed no distribution, estimate or answer. Each of [five positional controls](correspondence/positions.json) was run independently on every question. No question reached an eligible learned property projection, so all five runs produced identical answers. This gives zero demonstrated gains. Accuracy conditional on applying a learned property cannot be estimated. The historical two-document run again had two answers, both exact.

The [preceding-story experiment](correspondence/preceding.json) used the immediately preceding one or two documents within each panel. One previous document added no preferred predictions across 113 eligible stories. Two added one incorrect prediction across 110. The previous [joint participant match](recurrence/pairs.json) is no longer preferred and had also been recovered by the positional control. [No joint transfer](correspondence/participants.json) was observed in the revised run. These overlapping conditions are separate from the independent question score.

## Controlled proof

The [focused tests](contract_correspondence.py) check permutation arithmetic, failure feedback, source withdrawal, copy resistance and learning from varying independent observations. The intervention changes which argument supplies the new property while moving that argument away from its old position relative to both ends. In the prose control the earlier observation concerns a statue in Accra. The new action concerns a sculpture in Bristol. The reader estimates **Cardiff** before seeing the report. The projection-disabled estimate differs. The answer remains conditional.

The [displacement experiment](correspondence/displacement.json) crosses two different earlier outcomes, two action directions, two field directions, two alphabets and two independent variations at each edge. All 64 consistent cases predict the correct new property and beat the five controls. All 64 changed reports contradict the frozen forecast. Evidence updates, replay and source withdrawal were checked for every pair. These are correlated test variants. They do not contribute to the independent score.

## Reproduction

[Regression evidence](correspondence/regression.json) covers 173 Lightsaber tests, 439 repository checks, 283 tests and 58 acceptance tests. All 953 passed. The 1,440 order and noise combinations passed. The earlier experimental controls and isolated wheel import passed. Legacy role accuracy stayed at 123/123. The 240-question legacy funnel reproduced all stage counts, EM 0.0417 and F1 0.0547.

Run from the checkout root with assertions enabled. The final three experiments print JSON for comparison with the stored files.

```sh
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
for suite in checks tests acceptance; do python3 -B -m unittest discover -s "$suite"; done
python3 -B -m checks.lightsaber.recurrence_eval --verify
python3 -B -m checks.lightsaber.correspondence_eval --verify
python3 -B -m checks.lightsaber.experiments.incidental
python3 -B -m checks.lightsaber.experiments.displacement
for mode in first last left right copy; do python3 -B -m checks.lightsaber.experiments.position "$mode"; done
```
