# U9 decision and evidence

**Keep the current CEMM repository.** U9 has a measurable advantage over U8 on the reserved two-article panel. Its ability to learn a new role by analogy still contributes no demonstrated gain there. The original passage benchmark is essentially flat, and the current Ember reader remains stronger on the 200 MC500 questions. No evidence supports retiring the whole current system or its private state.

[Eleven case studies](TRACES.html) · [Paired results](evidence/results.json) · [Receipts](evidence/receipts.jsonl) · [Replay](REPRODUCE.md)

## What failed, by stage

The [U8 audit](evidence/trace8.json) covers the 7,631 previously seen questions. These are development measurements. The examples were selected to diagnose mechanisms.

| Stage | What U8 retained or did | What the question required | U9 intervention |
|---|---|---|---|
| Ownership | The name, profession and event were separate records. | Use the original participant and address across the relevant records. | Preserve claims and source, scope, span and role coordinates in a common session cut. |
| Construction | A parenthetical and a restricted common noun left no usable topic in the food example. | Keep the description and possible plural link. | Retain the full restricted description and make the cross-mention reading conditional. |
| Acquisition | Examples were available to two specialized requests. Neither request appeared in 7,631 questions. | Put active descriptions and possible role correspondences into ordinary candidate competition. | Project question-relevant evidence onto eligible candidate positions. Preserve unresolved participants and conflicting types. |
| Binding | Two actors designed the same thing. The requested profession did not constrain the actor. | Bind the property to the actor on that path. | Prefer a direct matching description while retaining candidates with missing types. An analogy stays conditional. |
| Multi-step computation | A birthplace could stop at the town. Numbers could detach from their units and endpoints. | Follow containment and keep each number attached to its own relation. | Compose bounded typed paths and bind qualified values with their premises. |
| Selection | 6,199 questions had a reference span. In 4,022 of those the first answer still missed. | Prefer the candidate satisfying the requested role over a related surface. | Refit the existing bridge selector on the prior fitting splits with 28 extra evidence features. No new question labels were acquired online. |
| Generation | A correctly selected person could lose a middle name. | Keep the requested short form and the source form. | Render a supported interior expansion with a visible name assumption. |
| Reversal | The first U9 run treated a football club as a forward through a shared modifier. | Preserve subject, marked target, and the owner of the founding date. | A post-lock relative-role path carries all three premises. The club and its location remain possible pronoun referents. |

A correct answer can still lack a complete derivation. The film-director example recovered the birth year through a single biography. The exceptional credit clause remained open. The narrative question about the mother's workplace still lacks a reliable speaker-relative pronoun link. The corresponding [delivery traces](evidence/trace9.json) expose candidates and supporting records.

## Prospective comparison

Two supplied supporting articles per question from [HotpotQA](https://hotpotqa.github.io/). Article titles, exact article texts and IDs were excluded against the previous fitted, inspected and tested sources covered by the manifests. Retrieval was outside the task. Only the question and prose reached open inference. The source distribution was selected locally. These are validation questions, not an official leaderboard result.

| Reserved questions | n | 1.50 | Current Ember | U8 | U9 first lock |
|---|---:|---:|---:|---:|---:|
| Bridge | 1,000 | 1 | 65 | 237 | 263 |
| Comparison | 90 | 0 | 1 | 3 | 6 |
| Total | 1,090 | 1 | 66 | 240 | 269 |

U9 gained 43 exact matches and lost 14. Exact agreement rose from 22.02% to 24.68%, a gain of 2.66 percentage points. The 95% paired passage-bootstrap interval was +1.38 to +4.04 points. Token F1 rose from 30.52 to 33.35, with an interval of +1.54 to +4.14 points for the change. The comparison subset alone includes a tie in its interval. Reader adapters differ. 1.50 returned seven answers and raised one KeyError, counted as a miss. Ember answered all 1,090. Neither adapter exercises every legacy capability.

Both readers returned 1,005 guesses, 49 clarification requests and 36 unknowns. U9 had 736 nonmatching guesses versus U8's 765. Exact disagreement is not a factual-error classification. No verified-answer or closed-meaning score is inferred from a guess. The 85 nonanswers remain in the denominator. No answerable clarification dialogue or 50% prior-grounding rate was established.

## What caused the gain

These interventions kept the same trained U9 selector. Effects overlap and cannot be summed. The narrower two interventions were added after the first results to localize the effect.

| Removed from the first lock | Exact | Restoring it gained / lost |
|---|---:|---:|
| [All 28 added ranking inputs and new activation paths](evidence/no-activation.json) | 217 | 57 / 5 |
| [Direct kind edges in the ranking view](evidence/no-descriptions.json) | 246 | 25 / 2 |
| [Recurring identity lookup and analogy lookup in the ranking view](evidence/no-mentions.json) | 268 | 1 / 0 |
| [Examples for analogical transfer](evidence/no-analogies.json) | 269 | 0 / 0 |

The broad intervention sets features to zero, which changes the input distribution. It is a sensitivity test. The paired U8 comparison remains the end-to-end baseline. The description result establishes practical use of observed classifications. It does not establish new rule induction. One selected analogy was wrong. The gain combines supervised selection and unlabelled source interpretation.

## What still fails

* Eligible reference spans were unchanged at 959/1,090. Counting exact compositions as well gave 962 versus 961. Of 821 misses, 692 had available candidates, 93 lacked a match despite a literal reference, and 36 had no literal reference. None of those 36 was recovered. Both non-contiguous generated guesses missed. Four explicit computations matched, 16 computed routes remained pending, and no exhaustion was flagged in this panel.
* Of 269 exact answers, 100 cited records from both articles, 57 overlapped all annotated evidence intervals and 64 lost exactness when either article was removed separately. Only 14 met both the overlap and two-removal tests. Only five also improved over U8 and lost the answer when activation was disabled. [Withdrawal receipts](evidence/withdrawal.json) include historical replay checks. These are dependence diagnostics. They do not certify the chain.
* On the original 5,251 questions over 1,846 passages, U9 moved from 1,829 to 1,828. MC500 stayed at 20/200 versus Ember's 24. The previously seen two-article groups rose from 146 to 168 of 1,100 and from 186 to 213 of 1,000. Across the mixed 8,721 cases the first lock scored 2,525 versus 2,445. This mixed total is descriptive only.
* The reserved median retain-and-answer time rose from 80.7 to 100.3 ms. Five workers took 203.9 seconds for the complete first-lock replay under concurrent load. These are observed costs, not a controlled speed measurement. Budgets cover only part of the work.
* The reader rebuilds temporary projections from retained records. It still lacks general cross-session induction, arbitrary scope and attachment recovery, reliable multi-sentence pronouns, a general causal simulator learned from prose and migration of the current chat database. Pretrained selector weights and speculative prior readings cannot authenticate a new fact.

## Post-lock correction

The initial U9 role-reversal error was inspected after scoring. The revised path aligns a descriptive subject with the marked argument of a relative clause and the dated property of that argument. It retains the local pronoun, rival referent, exact source records and assumption. Eleven additional controls cover correction, ownership, scope and ambiguity. [The final replay](evidence/replay.json) is retrospective and carries no additional holdout credit. The full first-lock reader can be reconstructed from the preserved files under evidence/locked.

The delivered replay scored 270 of 1,090 and 2,526 of 8,721 overall. Only one answer changed. Another 100 receipts changed evidence metadata only. Removing either article defeated the corrected answer. The clean-source checks passed 373 unit tests, six HTTP tests and nine effect checks. The archived development controls scored 40/40, 40/40 and 29/30. The remaining failure was a join.
