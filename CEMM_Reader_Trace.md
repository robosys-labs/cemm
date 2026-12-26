# CEMM Sapiens 1.5.0a8 · Continuous reconstruction

23 December 2026 · Experimental source and evidence release

**The design change is justified. General comprehension remains unproven.** An incomplete reading now has a representation, live identity alternatives and a graded contribution to an estimate. The best answer system on the external questions is still N21 estimate. The a8 estimator loses exact answers compared with a7 passage search on both external datasets. I would keep this build for research and keep a7 available as a baseline.

## The main finding

The most consequential defect is losing or misweighting the connection between a source expression, an entity, its role in a specific occurrence and the question. Execution is necessary for effects such as balances and temporal order. It cannot recover a participant that vanished earlier. The earlier audit below traces 34 of 42 misses on one independent set to source or question alignment. That classification is a manual first-failure analysis. It does not establish a universal causal partition.

A hard alignment filter removed 108 correct SQuAD excerpts and added four in a7. A8 removes that user-facing switch. Each ordinary question now accumulates partial paths and candidate weights before a separate check looks for an executable witness. An unresolved constraint remains part of the reconstruction. A contradiction has its own record. The original fully bound solver is still used to authorize claims, calculate quantities and replay evidence. It no longer determines whether a partial reading exists.

## A direct test of continuity

I used a three-step source intervention. “Ada met Jo. She laughed and smiled.” leaves two possible actors. A later description, “Ada is a girl,” supports an earlier possible referent without proving that Jo cannot also be a girl.

| Active evidence | Ada actor weight | Jo actor weight | Estimate for who laughed |
|---|---:|---:|---|
| Original sentences | 0.500 | 0.500 | Tied |
| Add the description | 0.667 | 0.333 | Ada |
| Withdraw the description | 0.500 | 0.500 | Tied |

The same distribution propagates to the coordinated action. The answer confidence for Ada was 0.309, lower than the actor weight because the answer model also considers incomplete coverage and other candidates. The weights are relative support under the current model. They are uncalibrated.

In a second test, “Mia put a cup on the desk” supports asking who put the cup on the desk. Adding “green” to the question introduces an unverified restriction. Coverage fell from 1.000 to 0.824 and confidence from 1.000 to 0.547. Mia survived as the leading estimate, while the factual answer was withheld. The word green and the missing constraint remain visible. The installed-wheel outputs are in trace/a8_wheel_smoke.json.

## Same questions, same inputs

These scores count normalized exact matches. MC160 was run open-ended without choices. SQuAD uses the 3,335-question U5 test split. Both are previously available benchmarks. The 192 recent questions are the three a6 story sets. The final 64 questions below come from a fourth independently authored set, D, created for the continuous reader. I kept these columns separate because their difficulty and scoring rules differ.

| Reader and output | MC160 /240 | SQuAD /3,335 | Recent /192 | Set D /64 |
|---|---:|---:|---:|---:|
| Sapiens a6 decision | 6 | 21 | 57 | 10 |
| Sapiens a7 passage search | 38 | 1,147 | 105 | 25 |
| Sapiens a8 verified decision | 6 | 21 | 72 | 12 |
| Sapiens a8 estimate | 25 | 1,017 | 105 | 24 |
| U10 guess | 42 | 1,318 | 84 | 20 |
| N21 ask | 6 | 78 | 32 | 2 |
| **N21 estimate** | **63** | **2,113** | **116** | **29** |

Set D contains 16 short stories involving ordinary details and references that may require later context. A8 supplied 57 estimates, of which 24 matched and 33 did not. It withheld seven. Its decision channel supplied 14 answers with 12 matches and two nonmatches. N21 estimate supplied 58 with 29 matches. No reader completed all four questions on even one story. Several questions require an inference by exclusion.

The set D score at first exposure was 24/64. After inspecting a separate set of controls, I corrected how a resolved operation contributes to competing hypotheses. The replay still scored 24. One output changed from “over rail” to “rail”, both accepted by the frozen key. The first run and final traces are both included. On the three earlier fresh sets A, B and C, the final a8 estimator scored 42, 25 and 37 out of 64. Those are retrospective results.

On 12 controlled pairs, the early a8 estimates tied on six individual questions even though execution resolved them. The final projection now supplies one additional graded constraint, so candidates that explain only the underlying event keep their earlier evidence but lose relative weight. The final estimate and decision channels both passed 24/24 questions and 12/12 pairs. This is development evidence.

## What confidence can tell us

Correct estimates on set D averaged 0.441 confidence and 0.784 coverage. Nonmatching estimates averaged 0.142 and 0.602. The highest-scoring group was small. A threshold chosen from this panel would be unreliable.

| Estimated support | Set D exact / attempted | MC160 exact / attempted | SQuAD exact / attempted |
|---|---:|---:|---:|
| Below 0.25 | 11/39 | 14/154 | 873/2,585 |
| 0.25 to below 0.50 | 3/7 | 7/14 | 120/159 |
| 0.50 to below 0.75 | 5/6 | 3/6 | 19/27 |
| 0.75 through 1.00 | 5/5 | 1/5 | 5/13 |

The breakdown shows a calibration problem. The highest score band on SQuAD was less accurate than the two middle bands. A score of 0.9 must not be read as a 90% chance of correctness. Exact match also penalizes some reasonable phrasings.

## Implementation boundaries

* **Source memory.** The active projection keeps source offsets, unresolved expressions and their candidate identities. New evidence, correction and retraction rebuild the source-owned distributions. Non-reflexive disjointness, reflexive equality and inherited actors constrain partial joins. A repeated word alone cannot prove that two entities are the same.
* **Partial bindings.** The kernel keeps compatible assignments, matched goal indices, open goal indices and the evidence attached to the path. Missing atoms cannot erase earlier bindings. Latent factors shared by a path are charged once. A source cannot donate an incompatible role to another occurrence.
* **Graded evidence.** The question and source accounts supply coverage. Candidate support combines completion, entity likelihood and the share of grounded restrictions. The inherited U5 span scorer supplies alternatives using the remaining support. Repeated proposals for the same value use their strongest witness. We reserve unresolved mass according to the strongest supported interpretation. These are explicit modeling choices, not a fitted posterior. Scores and span ordering can be wrong even when a proof replays.
* **Limits.** The grammar can still fail to propose a predicate or force an early attachment. The initial source interpreter and fact store have not been replaced by a fully joint probabilistic model. Most partial alternatives influence reconstruction and estimates. They do not automatically execute transitions, train rules or persist across independent documents. Each revision still rebuilds the active view. The default search budget of 32 bounds retained hypotheses. On set D, 62 of 64 questions flagged truncation of the span or binding search. One had a truncated binding attempt. Source offsets remain available even when alternatives are pruned.

**Concrete remaining defect.** Imani and Zuri each had a bell. One girl dropped hers, while Zuri kept hold of her bell. A8 estimated “girl” with low support and N21 estimated “Imani and Zuri”. The answer requires retaining both candidate owners, distinguishing their two bells and using the later possession state to eliminate one earlier actor. A frequency or agreement advantage for Imani would be insufficient. The next implementation should propagate state constraints back through identity assignments, then test whether reversing the final owner reverses the answer and whether removing that evidence restores uncertainty.

## Verification and use

All 393 suite tests passed, including 20 partial-binding and continuity tests. The inherited diagnostic was 98/100. The isolated wheel test, source hash manifest, earlier failures, raw answers and grading scripts are included. No deployment, repository push or model refit was performed. Summarization and child equivalence were not re-established.

Use `reader.decide(question)` once. Inspect `estimate`, `confidence`, `coverage`, and `reasoning.distribution` for the open interpretation. Inspect `value`, `status` and `verify` for the separate factual commitment. A source-backed answer can be semantically wrong. The optional NumPy model is needed to reproduce the graded span results. The comparison CSV has 4,313 rows across the external benchmark, the original 458 questions, four independently written sets and 24 controlled questions. The supplementary a4 and transfer panels appear in the separate a7 replay data.

---

# Earlier investigation · Sapiens 1.5.0a6 through 1.5.0a7

The remainder records the controlled changes leading to a7. Its alignment switch and installation references apply only to that intermediate build. In the replay archive, the a7 release is in the folder named final. The current release is in a8.

## 1. External results

I used the 3,575 original test IDs in the supplied U5 archive, consisting of 60 MC160 stories and 688 SQuAD passages. Each engine received the same original passage and open question. No answer options, prior predictions or references entered the readers. The scorer uses the archive's unmodified U5/scoring.py with best-reference exact match and token F1. Booleans become yes or no. All original IDs count, including seven repeated passage–question pairs. Errors are retained as failures.

| Mode | MC160 exact /240 | Supplied | F1 % | SQuAD exact /3,335 | Supplied | F1 % |
|---|---:|---:|---:|---:|---:|---:|
| Sapiens a6 decide | 6 | 18 | 3.43 | 21 | 72 | 1.09 |
| Sapiens a7 decide | 6 | 18 | 3.57 | 21 | 72 | 1.09 |
| Sapiens a7 predict | 8 | 54 | 5.24 | 250 | 690 | 9.39 |
| Sapiens a6 retrieve | 38 | 195 | 21.75 | 1,144 | 3,073 | 43.80 |
| Sapiens a7 retrieve | 38 | 195 | 21.89 | 1,147 | 3,081 | 43.91 |
| Sapiens a7 aligned retrieval | 34 | 182 | 19.48 | 1,043 | 2,791 | 39.98 |
| U10 guess | 42 | 178 | 22.57 | 1,318 | 3,068 | 48.28 |
| N21 ask | 6 | 11 | 2.78 | 78 | 100 | 2.63 |
| N21 estimate | 63 | 210 | 37.18 | 2,113 | 3,101 | 72.11 |

These are open-answer scores. The original multiple-choice task would be a different experiment. Only 127 of 240 MC160 answers occur verbatim after normalization, compared with 3,303 of 3,335 SQuAD references. Partial overlap and legitimate paraphrases can fail exact match. On MC160, N21 estimates answered all four questions exactly on zero of 60 stories, U10 on one and the a7 decision route on zero. A high rate of span matching is weak evidence of a coherent story model.

The a6 reader failed to ingest two SQuAD passages affecting ten questions. The a6 predict route also encountered variable-length diagnostic records. All final a7 public modes ran to completion. The final results include the fixes, and the earlier error outputs are preserved. Existing benchmark exposure and training overlap are unknown. These are historical transfer tests, not claims of uncontaminated training.

## 2. Was the harness misleading?

Yes, when comparing different kinds of output. A6's original 22/64 on the literal set reproduces. Its looser retrieve mode scores 39/64, the same number of matches as U10, with 19 nonmatching responses against U10's nine. On the 192 recent questions it gets 93 while U10 gets 84. The conservative a6 decision score of 57 includes four correct abstentions. The higher retrieval scores sacrifice that protection.

* Sapiens decide executes a query and replays evidence. Predict and retrieve retain decisions and can add tentative spans on eligible unknowns. Aligned retrieval is optional in a7 and restricts the source pool when a question has known event bindings.
* U10 runs its native open guess route. Clarification requests and unknowns count as abstentions. On the 458-question replay all audit and plain answers agreed. All 1,564 source-removal checks restored the previous result.
* N21 runs the supplied runtime's bilateral.Reader().world21(). Both ask and estimate can predict. Across 458 questions, ask supplied 91 observed and 30 predicted answers. Estimate supplied 91 observed and 333 predicted. On 76 recent questions it got right where a6 decide failed, 69 came from compare19, five more were join21 predictions and only two were marked observed.
* The unit of ingestion matters. Splitting the 113 documents into separate sentence owners changed 273 N21 estimate values, reducing answers supplied from 424 to 191. It changed eight ask values. The whole-document route is the primary result. Reversing order produced no changes. For Sapiens a6, reversing questions, disabling learning or ingesting each sentence separately under the same source changed zero decisions. No question writes were seen in N21. The source ownership change also changes discourse context.

## 3. Story panels

Each cell gives **matches / supplied answers that missed the key / complete stories**. A complete story requires all four answers. Listed aliases count, articles and punctuation are removed, and a required abstention passes only when no answer is supplied. These tests have a different scorer from U5. On the single published Gutenberg passage, Sapiens scores 5/10 under the common scorer, 6/10 under the legacy exact scorer and 10/10 under its permissive rule. These differences matter when comparing reports.

| Mode | Recent 192, 48 stories | Literal 64, included in recent | Historical 256, 64 stories |
|---|---:|---:|---:|
| Sapiens a6 decide | 57 / 6 / 1 | 22 / 1 / 1 | 178 / 0 / 20 |
| Sapiens a7 decide | 72 / 3 / 3 | 35 / 0 / 3 | 180 / 0 / 21 |
| Sapiens a7 predict | 77 / 7 / 3 | 37 / 1 / 3 | 182 / 1 / 21 |
| Sapiens a6 retrieve | 93 / 75 / 2 | 39 / 19 / 2 | 211 / 34 / 32 |
| Sapiens a7 retrieve | 105 / 65 / 3 | 48 / 12 / 3 | 213 / 33 / 33 |
| Sapiens a7 aligned retrieval | 101 / 54 / 3 | 47 / 8 / 3 | 205 / 32 / 32 |
| U10 guess | 84 / 57 / 2 | 39 / 9 / 2 | 143 / 57 / 5 |
| N21 ask | 32 / 5 / 0 | 13 / 4 / 0 | 91 / 5 / 0 |
| N21 estimate | 116 / 62 / 7 | 49 / 11 / 6 | 176 / 61 / 9 |

The 458-question panel includes 448 previously authored questions and ten on the Gutenberg passage. An additional 64-question a4 development panel and the 64 related-construction controls are reported separately in release_summary.json. The 458 and 192 results overlap. The replay CSV also includes 24 contrast questions. Do not average these panels into a single accuracy claim.

### Independent prose

Each new set was written independently without access to the code. The sets have 16 short three-sentence stories, four questions per story, and prewritten aliases. These are authored tests for this project. No edits were made to the keys after predictions. For example, the final set rejects “aunt” against “her aunt” and “Maya's aunt”. That strict failure should not be interpreted as a definite misunderstanding. Per-question traces allow manual review.

| Mode on final code | Set A replay /64 | Set B replay /64 | Set C first exposure /64 |
|---|---:|---:|---:|
| Sapiens a6 decide | 21 / 1 / 0 | 8 / 2 / 0 | 20 / 2 / 0 |
| Sapiens a7 decide | 23 / 1 / 0 | 9 / 3 / 0 | 20 / 1 / 0 |
| Sapiens a7 predict | 26 / 4 / 0 | 12 / 10 / 0 | 23 / 4 / 1 |
| Sapiens a6 retrieve | 41 / 16 / 2 | 23 / 38 / 0 | 35 / 25 / 1 |
| Sapiens a7 retrieve | 41 / 15 / 1 | 24 / 38 / 0 | 37 / 23 / 1 |
| Sapiens a7 aligned retrieval | 38 / 15 / 1 | 22 / 31 / 0 | 36 / 20 / 1 |
| U10 guess | 33 / 13 / 0 | 21 / 27 / 0 | 26 / 22 / 0 |
| N21 ask | 14 / 0 / 0 | 8 / 0 / 0 | 11 / 1 / 0 |
| N21 estimate | 49 / 14 / 4 | 34 / 21 / 2 | 46 / 12 / 3 |

A7 decisions scored 22/64 at first exposure to A, 9/64 at first exposure to B and 20/64 at first exposure to C, with zero whole stories on each. Later replays of A and B are development evidence. The new build was frozen before C was opened. Scoring a7 on A again recovered an additional plural subject. The small samples do not support a general improvement claim.

## 4. Where the loss occurs

The earliest visible failure is a diagnostic label, not proof of a unique cause. Multiple stages can fail on one question. Paired interventions isolate the individual mechanisms.

| a6 endpoint on the 135 recent non-passes | Count |
|---|---:|
| Unresolved question terms, including particles and names | 33 |
| Requested event absent from stored operations | 28 |
| Requested event present but no joint binding | 26 |
| Non-event or other query without a supported binding | 25 |
| No grounded construction | 14 |
| Answer supplied but failed key | 6 |
| Replay withheld an answer | 2 |
| Competing or unresolved answer | 1 |

Bypassing replay changes 57 to 59 matches on the 192 questions. Among the 135 misses, 77 have an accepted answer somewhere in the retrieved alternatives, and 40 have it first. This is hindsight coverage, not achievable accuracy from an oracle. All six a6 nonmatching commitments on that panel passed native replay.

On the first independent freeze I inspected the 42 non-passes against source arguments, query plans, operations and answers. I classified 26 by a missing source argument or occurrence, eight by question binding, four by competition or incomplete rendering, two by a missing executable bridge and two by an unclear premise. Of 42 misses, 28 asked for an explicit detail. Four required deriving a state, and two of those were blocked earlier. The row-level judgements and uncertainty are in fresh_attribution.csv. This small audit supports prioritizing joint source and question reconstruction. It does not establish that exactly two questions would benefit from better world knowledge.

The larger benchmark agrees that proof rejection alone explains little. Among a6's 234 MC160 non-matches, 97 had no supported binding, 75 no grounded construction, 41 unresolved terms, 12 a nonmatching answer and nine other outcomes. Of the 59 N21 estimate recoveries, 56 were predictions. On SQuAD, 1,424 a6 failures had unbound terms, 931 lacked a grounded construction and 849 had no supported binding. Six were withheld by replay. These endpoint counts do not distinguish incorrect statement analysis from an incorrect question plan.

### Counterexamples from the traces

* **MC160 T10.** U10 and N21 returned New York. Sapiens represented York as the location and new as an attribute. The output lost a material part of a name while passing replay. The cause sits in nominal identity and rendering.
* **MC160 T81.** N21 estimate selected Mom and U10 abstained. Sapiens had no binding for the requested helper. Its broad retrieval recovered Mom. Making the parse mandatory removed that useful excerpt. On MC160 the aligned filter loses five broad hits and gains one. On SQuAD it loses 108 and gains four. This is why alignment is opt-in.
* **First prose A, question 1.2.** The stored use event contains Nell, leaf and sail. The inverse question selects the wrong operator and an instrument slot. Adding physical knowledge does not repair the addressing error.
* **Quantity and time.** The same question was applied after swapping recipients' amounts, reversing temporal direction or varying an outgoing transfer. A6 stored the recipient but omitted it from the quantity query. It also verified pear on both sides of a before/after reversal. Yet it correctly calculated six and five after giving away two and three of eight beads. Both U10 and N21 estimates repeated eight. These failures have different causes.
* **N21 role projection.** A diagnostic-only change from a patient restriction to its nested material path recovered Dad in the oil example. Trying arbitrary paths also produced unrelated answers. No one-path substitution supplied the missing inventory. The comparative reader is useful for proposing spans, but copying its output would import its mistakes.

## 5. What changed in a7

Changes are in the nucleus and English adapter. Test stories, keys and competing readers are absent from the runtime. The new morphological and semantic categories are declared in the curriculum. No ranker was refitted.

| Mechanism | Change and limit |
|---|---|
| Nominals and events | Exclude determiners and attributes from reduced-clause heads. Preserve a unique finite predicate in a bounded clause. Store a measure's material separately from the contents of a container. A box of rice licenses containment but does not identify the box with rice. |
| Inverse constraints | Preserve requested roles across one event variable. Rebuild explicit complements after a counted noun was incorrectly treated as a verb. Let all matching sources participate, including contrary evidence. This is still a limited inverse compiler. |
| Time and scope | Preserve directional time phrases, time-limited settings and ordinal order for two linked clauses. Future-perfect state intervals stay projected. The full state history is not globally reordered. |
| Quantity and action | Keep a transfer's recipient, item, event amount, stock, absolute frequency and relative increment distinct. Check a live prior basis, explicit operation and dimensions before executing an update. A remaining balance cannot invent a keeping event. |
| Evidence and retrieval | Keep passage search separate from factual answers. A stricter optional filter checks event and participant compatibility. Its suggestions have no proof privilege. Unknown role structure can still suppress good passages or admit bad ones. |

### Checks

* The final three suites passed 168, 58 and 147 tests, 373 in total. The existing oral diagnostic scored 98/100, related constructions 60/64 and controlled contrasts 90/90. Two old 1.4 reports absent in a6 remain absent. The diagnostic data and seal checks ran.
* On 12 fixed-question pairs, a6 decide passed both sides of ten, U10 eight, N21 ask eight and N21 estimate ten. A7 decide passed all 12, including the two unsupported sides. Its loose retrieval answers both unsupported questions. Optional alignment withholds both. These are development controls.
* A vocabulary perturbation crossed six actor names, four recipient pairs, three count nouns and two questions per story. A6 passed 0/144, an intermediate a7 passed 96/144, and the final compiler passed 144/144. The middle build still dropped recipients when the measured noun was mistaken for the action. This controlled family is narrow. It received development attention and is excluded from the holdouts.
* The installed wheel was exercised separately. Broad passage search can still quote text about a projected event. Use decide for commitments and treat search results as leads.

## 6. What to implement next

1. **Measure candidate loss before ranking.** Keep a source-span graph for every material expression, including multiword names, role markers, unresolved clauses and competing antecedents. Track which readings survive ingestion, question inversion, joining, execution and rendering. A selected substring is insufficient.
2. **Use the same role graph in both directions.** Bind the question hole while keeping each overt restriction and its governor. Retain alternatives when the head or participant is ambiguous. Use retrieval to propose missing bindings. An incomplete parse must not permanently veto an alternative. Require independent support before promotion.
3. **Separate validation from discovery.** On a new blind panel, independently annotate a sample of intended source facts and question constraints. Replace only one layer at a time in diagnostic copies. Compare a corrected source, a corrected question, both corrected, and then any missing transition. Record both recovered answers and new false commitments. This would measure the causal contribution of execution more directly.
4. **Advance only on whole stories.** Require repeatable gains on unseen narrative questions, complete stories, swapped roles and endings, unsupported questions and faithful retellings. None of the results above establishes full child-level reading, autonomous learning or faithful free summarization.

## Provenance and replay

The work follows the supplied 1.5.0a6 branch. It makes no claim about a separate 1.6 or 1.7 branch. The verification pack contains the original reader runtimes, final source, frozen inputs, native status and evidence, the scoring programs and instructions in trace/README.md. The standalone build includes its own installable wheel.

| Source | SHA-256 |
|---|---|
| CEMM_Sapiens_1.5.0a6.zip | ff17fb57559c33ad3d137bdfff1856900b392be945233665b5586f8c008fa98f |
| CEMM_U10.zip | 81eeee957284e9b4bed06da1d1c36a59c6635097c3692ee3d0d14a9554985257 |
| n21.zip | e0d47a2e12bb5ea6dd3e2a8e062f2df48ba167a59d91bd6f1392b3883ac95c21 |
| CEMM_Unified_Nucleus_U5.zip | 5a6ac8856eddb019a3bab18bd6a5e314f962cbb0dd7ab078a55dce6c18cd1e96 |
