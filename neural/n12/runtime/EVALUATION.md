# U10 decision · 17 December 2026

**Keep the current CEMM repository and private data.** U10 is a research build. The [pre-score criteria](evaluation/GATES10.md) require a clear gain over delivered U9, parity with current Ember on MC500, safety, workflow coverage and migration readiness. The fresh interval crosses zero, Ember retains its MC500 lead and private-state migration remains unimplemented. No repository archival or replacement was performed.

[Visual debugger](TRACES.html) · [Efficiency](TRACES.html#efficiency) · [Full measurements](evidence10/results.json) · [Paired receipts](evidence10/paired.jsonl) · [Reproduction](REPRODUCE.md)

## Why ordinary prose produced zero native entities

In U9, Machine.retain proposes reading events. View replay allocates ENTITY only for explicit entity registrations. A reading event instead produces EVIDENCE, an anchored OCCURRENCE, a scope SYMBOL, token VALUE, RETAINED expression and a signed CLAIM. Its sign belongs to retention of the utterance. The temporary Session uses Port keys for names, nominal descriptions and calendar values. Matching a name can retrieve a useful edge without ever creating a native participant. Answer binding then normally substitutes a token VALUE. The [U9 debugger](TRACES_U9.html) captured 86 claims and 52 last-session positive rows across 17 cases, with zero ENTITY allocations. On the 702 fresh questions U9 recorded 4,888 claims and again zero ENTITY allocations.

U10 allocates a provisional ENTITY per source-owned mention at replay. The entity payload preserves claim, occurrence and character slot. Its native expression carries all three and the entity reference. Names retrieve alternative occurrences without merging their identities. Signed relation expressions preserve the owning claims. Session role proposals, a recurring-participant index, typed substitution and guarded joins consume this structure. No provisional identity enters View.ids or the authenticated world. Revision rebuilds the active cut. The mechanism is transient and bounded. Capitalization and existing ports propose mentions, so dates, adjectives and fragments may receive surplus handles and lowercase subjects can still be missed.

## Where the evidence goes

| Fresh measurement | U9 | U10 |
|---|---:|---:|
| Entity proposals at replay | 0 | 17,177 |
| Entity proposals by end of query | 0 | 17,348 |
| U10 proposals consulted at least once | — | 8,471 |
| Candidate substitutions using proposal handles | — | 2,484 |
| Questions with at least one session relation | 553 | 553 |
| Questions with unrestricted kind rows | 485 | 485 |
| Eligible reference span | 622 | 622 |
| Reference span or exact composition | 624 | 624 |
| Composition returned a reply | 14 | 14 |
| Exact composed result | 3 | 3 |
| Correct with both articles cited | 63 | 65 |
| Correct with all annotated intervals overlapped | 32 | 31 |
| Live state writes observed | 0 | 0 |

A consulted proposal is a distinct handle seen by a candidate feature, join or slot fill. Fills count operations across alternatives. Neither metric establishes correct identity. There were 47,899 contextual feature inspections and 1,771 inspections with a repeated proposal. Native relation expressions include signed rows and collapse identical expressions before dispute filtering. The profiler separately counts unique surviving session edges by owner, relation and address.

The 101 description requests included only one with an exact unrestricted kind description matching the full requested type. Only one marked argument was examined and no new participant join closed. After locking, that case was inspected. The requested English actress had a matching description and an appearance in a coordinated object list. The list followed a predicate without a nearby prepositional role marker. The restricted join did not bridge it. Both readers already ranked the correct name first. The other 100 requests require separate investigation of missing observations, goal decomposition and type compatibility. Their misses do not all share a demonstrated cause.

The strongest remaining constraint is the narrow set of descriptions and role structures consumed together. Useful partial types and modifiers should guide hypotheses under local guards even when full types differ. Preserve exact occurrences, negative evidence, actor direction and incompatible owners. A role fit cannot authenticate a type. The new explicit joins run during the question. This is still bounded query-time composition, with no general autonomous induction or dependency-local online convergence.

## Inspected cases

* **Guest artist.** U9 kept birth information and ranked two occurrences of the answer fifth and seventeenth. Its direct-type control still chose Rihanna because activation.description accepted only restriction edges. U10 joins the list mention, alternate name and biography subject using the existing unifier. The span winner remains Rihanna. Composition returns The Weeknd with records 3 and 5. Withdrawal of 5 restores Rihanna. Withdrawal of 3 removes the guest answer. The alias and subject continuity remain conditional. Removing the album introduction leaves the answer intact, so full album ownership remains unproved.
* **Narrative location.** The source-relative possessive topic can now continue through two pronouns. The result “in the attic of our house” retains the restriction. It misses the shorter exact reference. No follow-up conversation was evaluated.
* **Date regression.** The biography year 1972 falls behind the film year 2005, with weights 0.3107 and 0.3160 respectively. Both survived. Evidence for the person and negative credit was insufficiently bound. This regression stays in the locked release.
* **Controls.** Separate denial, conflicting reports, absent evidence, competing names, scope, source isolation, budgets and historical replay are tested. All 82 independent withdrawals for the 16 paired cases recovered the earlier full audit at the original cut. A response can stay unchanged despite a different premise set. Neither withdrawal sensitivity nor string match is a proof of comprehension.

## Paired results

| Panel | Questions | U9 exact | U10 exact | Gains / losses | U9 → U10 F1 |
|---|---:|---:|---:|---:|---:|
| New two-article validation | 702 | 184 | 190 | 14 / 8 | 35.73 → 37.00 |
| Original 1,846 passages | 5,251 | 1,828 | 1,829 | 23 / 22 | 43.51 → 43.61 |
| Earlier 1,090 | 1,090 | 270 | 278 | 23 / 15 | 33.44 → 33.96 |
| MC500 | 200 | 20 | 20 | 0 / 0 | 16.52 → 16.81 |
| All earlier evaluation questions | 8,721 | 2,526 | 2,546 | 78 / 58 | 36.99 → 37.30 |

The last four rows overlap and are retrospective. The original panel includes 19 inputs where no query view was opened, 21 across the full earlier panel. Their original responses stay in the totals. The harness separately checked an empty-effect replay on these inputs. Twelve earlier questions reported incomplete work, ten in the original group. No fresh question flagged exhaustion. The 702 fresh cases use two supplied supporting articles from the locally available HotpotQA validation file. Source selection excluded previously manifested IDs, support titles and exact articles. Retrieval was outside the task. This is a local validation sample with no official leaderboard claim.

Fresh exact agreement rose from 26.21% to 27.07%. The paired 20,000-resample 95% interval for the +0.85 percentage-point change was −0.43 to +2.14 points. F1 changed by +1.26 points with interval −0.10 to +2.67. Current Ember scored 49/702, and 1.50 scored 1/702 under the historical open-response policy. Current Ember scored 24/200 on MC500. U10 made 461 wrong guesses versus U9's 467 on fresh text. Both produced 36 clarification requests and 15 unknown replies. Pending clarification is unfinished interaction. Eighty questions lacked a matching span. All comparisons retain every input.

The selector was refitted using only the prior fit7 and mix7 training sources. With the U9 selector restored, U10 scored 184. Masking the new participant feature columns produced 186, with eight gains and four losses when enabled. Masking changes the feature distribution. Removing the two new explicit joins preserved 190, with no flips. The fresh gain is attributable to selection changes at the system level. No independent fresh gain from the new explicit composition or autonomous rule learning was demonstrated.

All scores concern first-answer text. Hypotheses remain unverified. Unsupported assertions, closed comprehension, working agreement and independent grounding were not adjudicated. No verified-answer accuracy or 50% grounding claim follows. The archived controls scored 40/40, 40/40 and 29/30. No scope or execution failure appeared in the tested controls. This is bounded evidence.

## Resource cost

[U9 profile](evidence10/profile_u9.json) · [U10 profile](evidence10/profile_final10.json)

Five workers per run, identical fresh sources and verified response equality. U10 used 97.93 ms of mean process CPU per question versus 91.81 ms for U9. Median wall time rose from 88.36 to 94.25 ms, p95 from 164.27 to 174.51 ms. Timing is machine-dependent. The final timing rerun added CPU counters and reversed execution order. Earlier runs showed substantial wall-time variation under concurrent load.

U10 mean wall time was 98.92 ms. Inclusive span work cost 93.40 ms, including 42.65 ms for base logits, 12.83 ms for span features and 9.99 ms for contextual selection. Native mention construction cost 2.03 ms and goal composition 0.57 ms. Nested timers overlap. The first optimization target is repeated dense scoring of span candidates while preserving the complete frontier and reporting incomplete exploration. The first comprehension target is connecting partial descriptions with the correct argument and scope. More allocated identities alone cannot deliver that result.

