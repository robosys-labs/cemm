# Lightsaber · discovering recurring event structure

**The reader learned which argument predicted a later state in the controls. No independent answer used a transferred effect.** The one matching participant pair in the supplementary experiment also matched a simple positional baseline. Learning the action's meaning in ordinary prose remains open.

## What the reader learns

[Recurrence](../../cemm_lightsaber/recurrence.py) proposes a correspondence from earlier, active observations. At the end of each new window it compares the observed action with earlier actions for which a subsequent observation is already available. It has no access to the new continuation or the question's answer. The windows are those of the existing reader. They can be clauses or sentences and may contain segmentation errors.

- Preserved intervals in the two action windows anchor substitutions. A uniquely occurring operand that earlier reappeared independently in the following window suggests a continuation slot. The slot includes the shorter surrounding flank. A fragment of a longer copied phrase cannot supply an independent single-word example. Competing frames for the same slot are ranked by retained context minus unmatched length after substitution. A tie preserves alternatives.
- A second participant can be projected when it was independently mentioned before the source action. A separate alignment between earlier windows binds that role in the new episode. Tied bindings stay visible and the first prediction survives. The joint check requires the predicted words at both positions in the observed order with intervening material. That material remains uninterpreted.
- A property prediction additionally needs a prior observation with an identified target and field. When no action literals survive, the target and its previous value anchor the intervals. The boundaries of those intervals can vary in distance. The learner requires variation across at least two previously observed targets, arguments and results before using this structural comparison. It still depends on the ordering of the landmarks and a recognizable field. It does not learn arbitrary paraphrase equivalence.
- [Native programs](../../cemm_lightsaber/situation.py) compete to reuse an argument or carry forward a prior value. An unrelated outcome remains possible. The [family-weighted learner](../../cemm_lightsaber/learning.py) counts repeated evidence once per family. A compatible but contrary report can lower a preference. Missing measurements leave the weights unchanged and count as misses for a committed prediction. These weights are uncalibrated.
- The [reader](../../cemm_lightsaber/facade.py) exposes `event_preview(prefix)`, `event_forecasts(prefix)` and `event_transfers()`. It rebuilds hypotheses from live evidence. Withdrawal removes their support. A question can use an aligned property through the existing [conditional projection](../../cemm_lightsaber/transitions.py). A predicted continuation alone cannot answer a question. The estimate keeps open dependencies, the ordinary validation record and all material witnesses. No forecast writes a fact or authorizes an effect.

The mechanism uses structural assumptions about order, boundaries and repeated arguments. It contains no story identifiers, vocabulary tables, verb-specific effects or question-specific templates. Aligning earlier windows is an additional search cost. This implementation reconstructs comparisons on demand, with no measured scalability claim for large archives.

## Atomic evidence

In the [prose control](recurrence/controls.json), one account describes bringing a canoe from Jos toward Wamba. Another describes shifting a skiff from Makurdi to Effurun. The reader then encounters a dinghy near Lokoja and an account of towing it past Idah. After masking the recurrent participants and prior values the three actions share no literal cue. Before reading the continuation the estimate changes from **Lokoja** with the new projection disabled to **Idah** with it enabled. The answer remains conditional.

The weight assigned to the predicted write starts at 0.8101. A confirming observation raises it to 0.9750. A report that the dinghy remained near Lokoja lowers it to 0.2759, with the unrelated alternative ahead at 0.4310. A report about a different matter leaves it unchanged.

The [intervention experiment](experiments/recurrence.py) holds each action fixed while moving the earlier outcomes among three different argument positions. It crosses action order, field orientation, source order and token relabeling. In 48 consistent trials, all 48 projections predict the observed role. The disabled projection gives 0, fixed first and last positions each give 8. Changing only the withheld observation gives **48 initial errors**. The forecasts stay unchanged until the contradictory report is read. Every trial tests replay and withdrawal. These [96 variants](recurrence/variants.json) are correlated mechanism controls.

The [13 focused tests](contract_recurrence.py) also exercise ambiguity, negative evidence, source correction, copied families, incomplete search, scope, changed participant order and retraction. The initial field implementation checked the wrong side of a value. Once fixed, persistence still yielded two valid directions. The revised test checks the requested field and explicitly requires both directions to survive.

## Independent passages

The [protocol](recurrence/protocol.json) preserves the [original panels, checksums and lessons](composition/protocol.json). Each passage gets a fresh empty journal without questions. Each forecast is reconstructed from the raw prefix through the triggering window. The same action and its pre-state without the earlier examples must produce no transfer. All 116 journals are replayed and withdrawn. Each of the 504 questions is separately evaluated with and without the new projection. The earlier development panels have been inspected.

| Panel | Stories | Questions | Candidates | Answers | Exact | Answers using a transferred effect |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary A6 | 16 | 64 | 10 | 0 | 0 | 0 |
| Prose holdout | 40 | 200 | 43 | 0 | 0 | 0 |
| MC160 open | 60 | 240 | 102 | 3 | 2 | 0 |
| **Total** | **116** | **504** | **155** | **3** | **2** | **0** |

Of 462 determinate questions, 2 received an exact answer. None of the 42 foils received an answer. The ablation changed zero candidate distributions, estimates or answers. The separate historical two-document condition reproduced 2 answers, both exact. The previous 58 event comparisons also reproduced. There were **zero eligible independent property transfers**, so their accuracy cannot be estimated.

Across 1,680 source windows, the [prefix audit](recurrence/audit.json) records 468 comparisons at 350 unique action endpoints. There were 46 further pending projections and zero reported resource truncations. A role forecast needs the new word to appear at the predicted offset with the retained flank. The table splits results at zero alignment gain, where the retained context balances the residual material. Both groups count.

| Context | Comparisons | No preferred prediction | Predictions | Hits | Misses |
|---|---:|---:|---:|---:|---:|
| Nonnegative gain | 24 | 5 | 19 | 1 | 18 |
| Negative gain | 444 | 46 | 398 | 0 | 398 |

One nonnegative prediction and 21 negative ones reused words already present in support. None of those were hits. The only match came from MC160 story 24. The earlier piano episode suggested that the next window would mention the guitar in its second position. Copying the last word of the triggering clause gave the same hit. The four questions attached to that story receive no transfer credit. Accidental alignments dominate the results.

In each compact audit row the columns are action start, action end, report span, training spans, group, gain, offset, flank, prediction, observed value, novelty and match. Offsets are zero-based from the left or negative from the right. The question rows contain story identifier, projection digest, use of recurrence, difference from the disabled projection, estimate, answer and exact match.

## Prior documents and paired participants

A [supplementary experiment](recurrence/stress.json) exposes the reader to the immediately preceding one or two stories in panel order. No teaching material was composed for the questions. Prior-document counts require a new prediction relative to the local reading with a witness from outside the current story. The same stories recur across conditions. Do not add these totals to the independent score.

| Prior stories | Eligible stories | Single role hits / calls | Weak role hits / calls | Pair hits / calls | Weak pair hits / calls |
|---|---:|---:|---:|---:|---:|
| 0 | 116 | 1 / 19 | 0 / 398 | 0 / 2 | 0 / 80 |
| 1 | 113 | 0 / 12 | 1 / 590 | 0 / 3 | 0 / 221 |
| 2 | 110 | 1 / 18 | 4 / 1,028 | 1 / 5 | 0 / 371 |

The [single-role scan](recurrence/preceding.json) preceded the [joint experiment](recurrence/participants.json). The joint experiment was designed after inspecting the matching case, which makes it exploratory. In MC160 story 5, before reading the next clause, the reader predicted **Chad** and **puppy** at the two ends of that clause. Withdrawing story 3 removed the pair. Withdrawing story 4 preserved it. Replaying the journal reproduced it. Copying the first word of the passage and the last word of the triggering window also recovered the pair. The reader did not predict the word connecting them or establish what changed. The [full paired log](recurrence/pairs.json) includes incorrect projections and ambiguous cases in the counts.

## Reproduction

Run from the checkout root with assertions enabled. The last three experiments write JSON to standard output for comparison with the stored files.

```sh
python3 -B -m unittest discover -v -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.recurrence_eval --verify
python3 -B -m checks.lightsaber.change_eval --verify
python3 -B -m checks.lightsaber.discovery_eval --verify
python3 -B -m checks.lightsaber.composition_eval --verify
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.discourse --verify
python3 -B -m checks.lightsaber.contract_transfer
python3 -B -m checks.lightsaber.experiments.recurrence
python3 -B -m checks.lightsaber.experiments.preceding
python3 -B -m checks.lightsaber.experiments.participants
```

The [regression record](recurrence/regression.json) covers 164 Lightsaber tests, 439 repository checks, 283 tests and 58 acceptance tests. All **944** passed. The order and noise experiment passed 1,440 combinations. The arithmetic, frontier, earlier transfer, correction and scoring experiments also passed. The wheel imported in isolation. The legacy role probe stayed at 123/123 triples. The 240-question SQuAD funnel retained exactly the same stage counts, EM 0.0417 and F1 0.0547. These legacy probes do not measure Lightsaber event understanding.
