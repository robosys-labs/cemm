# Milestone 55 validation

The supplied Milestone 55 archive includes Milestone 54. All 28 archived runtime files matched its manifest. This checkout combines that release with the earlier work on incomplete meanings, motion, counting and proof search. The 55 archive SHA-256 is `e3ff9fa74f8b2d5a1ea74bda943f90cd180aac624b32e31912fdf6c84c10bf07`. [Milestone 53](evaluation/VALIDATION53.md) · [Milestone 54](evaluation/validation_m54.md) · [Milestone 55](evaluation/VALIDATION55.md)

## What CEMM can learn from one definition

“To lorve means to become closed” binds the participant in *lorve* to the thing that becomes closed. A box and a door can each fill that role. The evidence for “What lorved?” includes both observations and the glossary. The same mechanism can bind a transition to a target kind, as in “To nevral means to change into water.” An observed movement toward a new state and an observation of the state itself remain distinct. [Action acquisition, reuse and withdrawal](tests/test_bound_action_meanings.py)

Two dictionaries exposed an order effect. Given one definition of *lorve* as becoming closed and a later one as becoming open, the earlier implementation still verified that the case had closed. Both sources now remain attached to the disputed word. A second word learned through *lorve* also loses its proof. Withdrawing the conflicting source restores the original reading. Choosing a source for the current episode replays that reading and keeps the choice local to the episode. [Disagreement, selection and replay](tests/test_definition_disagreement.py)

“I have three messages” and “I have one message” can describe different situations, but the text alone supplies no change between them. CEMM retains both counts. A transfer that needs the disputed balance waits for evidence. A verified observation of three and a goal of at least three together answer “Do I have enough messages?” An ordering such as “Esi has more messages than Jo” can be known while both counts are unknown. “More water” leaves the unit of measurement open. [Count history](tests/test_count_evidence_history.py) · [Native comparisons](tests/test_native_count_bridge.py)

## What survived a real support conversation

We replayed the three posts in the Mozilla thread used by the release. All three post hashes match the published receipts. Originally, the first post produced eight unresolved units and lost the supplied speaker. “I can receive emails with no problem” now retains the customer, the receiving relation, the email and the modal *can*. The words “with no problem” stay attached with their exact source span. Across the thread the final run classified one unit as grounded, one as partial and thirteen as unresolved. All three strict semantic probes remained unverified. [Mozilla source](https://support.mozilla.org/en-US/questions/1471452) · [Attachment tests](tests/test_qualified_modal_fragments.py) · [Replay results](evaluation/nucleus55_integration.json)

The faulty attribution could also give one speaker another person's answer. Ari said “I am online.” Bea then said “The emerald is near the.” The earlier engine answered Bea’s “Am I online?” using Ari’s sentence. The current answer is unknown for Bea. Ari’s historical answer still verifies, and the unfinished sentence creates no emerald. [Attribution and identity tests](tests/test_attributed_gaps.py)

## Repeat measurements on the integrated 55 runtime

| Task | Result |
|---|---|
| 20 previous bAbI location stories | 10/20 fully verified unaided, 20/20 with the matching glossary, 10/20 with an unrelated glossary. Zero wrong locations in all three arms. |
| Six previous external prose excerpts | 3/6 tentative subject–relation pairs on the original wording. With the verb hidden, 0/6 unaided, 2/6 with the matching definition, 0/6 with unrelated material. No original source proposition fully verified. |
| Wrong-subject, wrong-action and scope probes | 4/4 positive proofs and 0/22 unsupported probes accepted. |
| Count, change and sharing problems | 11/13 numeric answers verified. All three underdetermined problems stayed open. |
| Support assessment | 38/57 probes passed, including 1/9 on the published examples. Zero supported foils. |
| Release checks | 14/14 modal and quantity checks, 14/14 feasibility checks, 15/15 prerequisite and temporal checks, 16/16 goal-planning checks. |

“Inez has 10 marbles. Inez puts them into groups of 3.” still loses the collection at “them.” CEMM cannot answer how many marbles are left over. “There are 18 tiles in a box” also fails to establish a container balance. The counting receipts include the failed question and decoding location for each. [Integrated receipts](evaluation/nucleus55_integration.json)

## Transfer to a new participant

A separate evaluator fixed four unfamiliar words, their definitions, fresh participants, wrong-source controls and follow-up questions before running either system. Each pass required the fresh participant’s assertion and the correct glossary hash in a verified proof. The untouched 55 release passed 0/4. The integrated engine passed 3/4. All three proofs survived reopening and lost support when the definition was withdrawn. Neither system asserted a positive answer about the wrong participant. [Frozen cases](evaluation/transfer55_cases.json) · [Release](evaluation/transfer55_release.json) · [Integrated run](evaluation/transfer55_final.json)

Ice could take the same role as snow in a change into water. A second measurement could take the same role in a change into a number. A second file could become unavailable. In the support case, “A server is online. A computer is online. The computer sarnived” left “the computer” ambiguous because both entities qualify. It left the question open. “What is seven times six?” and the question about a Python function's output also stayed open.

## Earlier Milestone 51 experiments

The checkout includes Milestones 45–51, the earlier counting and tentative-definition work, and the changes described below. The 28 runtime files in the supplied archive matched its release manifest. The release adds scope-preserving questions, exceptions, prerequisite-aware planning and partial meanings for support conversations. [Milestone 51 release notes](evaluation/VALIDATION51.md) · [Prior integrated baseline](evaluation/INTEGRATED44.md)

## What changes in a conversation

**A destination can establish a new location.** “John travelled to the garden” supplies a mover, a destination and a completed event. In a chronological episode CEMM can verify John’s new location from that event. “John travelled toward the garden” supplies a direction. The same native role contract controls the actual transition, hypothetical rehearsal and independent proof replay. A route does not supply an arrival. [Endpoint and scope tests](tests/test_motion_endpoints.py)

**An unknown verb can retain its participants.** When a sentence admits several boundaries between its subject and its predicate, CEMM keeps the alternatives with their exact source spans. A separate use of a word can change which boundary gets a glossary lookup. An indefinite noun can constrain the participant’s kind while its identity stays open. [Open-interaction tests](tests/test_open_interaction_acquisition.py)

**A definition can carry a relation.** After “Heat telns through space,” the glossary entries “To teln means to sorven” and “To sorven means to move downward” supply a native direction. The fuller candidate for the named process is heat moving downward through space. A shorter reading, heat moving, remains possible. The learning survives reopening, and withdrawing the supporting definition retracts the dependent reading. [Definition tests](tests/test_modified_action_definitions.py) · [Answer and evidence](evaluation/nucleus51_regressions.json)

**A later observation can settle one question.** If Nia does something unfamiliar to a cog, then reports having seven marbles and getting two more, the count of nine depends on the two later inputs. Withdrawing the seven-marble observation reopens the count when the remaining calculation draws on a balance from before the unknown action. [State proof tests](tests/test_state_proof_boundary.py)

## First frozen experiment

The evaluator, six new public excerpts, expected roles, masking rules and controls were fixed before scoring. Each prose trial recorded the direct native query and the tentative meaning available after a follow-up naming sentence. A correct subject and relation counted as a candidate even when another part of the sentence remained open. Each masking condition replaced 20 of 36 annotated distinct content words across the six excerpts. [Inputs, sources and scoring rules](evaluation/nucleus51_inputs.json) · [Results](evaluation/nucleus51_results.json)

| Fresh public prose | Integrated 51 baseline | First nucleus revision |
|---|---:|---:|
| Correct tentative subject and relation, original text | 2/6 | 3/6 |
| Masked text with verb visible | 1/6 | 2/6 |
| Hidden verb, no glossary | 0/6 | 0/6 |
| Hidden verb, matching glossary | 1/6 | 2/6 |
| Hidden verb, unrelated glossary | 0/6 | 0/6 |
| Direct source proof of the subject and relation, original text | 0/6 | 0/6 |

For “Sound travels one mile every 5 seconds,” CEMM retained sound moving. The distance per elapsed time remained unbound. For the USGS excerpt beginning “Water seeps into the ground,” restoring the word *seep* still left its native action unknown. Four positive controls verified and all 22 false probes lacked support. [Weather Service excerpt](https://www.weather.gov/ffc/lightning_safety) · [USGS excerpt](https://pubs.usgs.gov/of/1993/ofr93-643/)

On the earlier 32 bAbI development stories, verified locations rose from 2 to 20. The separate first holdout covered 168 different stories and scored a later question in each. A pass required the exact place, a verified current answer and the publisher’s supporting sentence in the proof. Full passes rose from **2/168 to 28/168**. On 23 stories the first revision still offered an old place as a fragment-supported current answer after an unfamiliar intervening action. None of those wrong answers passed complete verification. [Independent results and examples](evaluation/nucleus51_results.json) · [bAbI task definitions](https://github.com/facebookarchive/bAbI-tasks)

## Current and last-known location

“Daniel travelled to the kitchen. Daniel journeyed to the garden.” With *journey* ungrounded, the second sentence identifies Daniel and bounds a possible destination. A possible change is enough to interrupt the inference that Daniel is still in the kitchen. His current location stays open, his last confirmed location is the kitchen, and the trace points to both sentences. The sentence contributes no observed arrival or evidence that a garden exists. Supplying “To journey means to travel” allows CEMM to replay the episode and verify the garden as Daniel’s current location.

The same rule applies to present-tense verbs. A question, a negation, a modal construction or movement by a different person leaves the prior location available. An unfamiliar noun after *to* can remain untyped. An explicit observation of Daniel’s location, a sourced definition of the verb, or a withdrawal of the intervening sentence can settle the question. [Current and historical location tests](tests/test_open_path_persistence.py)

The second revision passed 414 tests and 171 subtests. On a development replay of the previous 168 stories, all 135 correct bindings remained, 42 had complete proofs, and all 23 stale bindings became explicit unknowns. Two new controls also checked the queried actor’s history, a different actor’s current location and a later observation. [Paired replays and controls](evaluation/nucleus51_confirmation_results.json)

The second holdout used the last question in each of 48 bAbI stories. The official English 1k and 10k test files are byte-identical. We therefore drew from the official English 10k **training** file and excluded any story sharing a queried fact prefix with either English 1k split. Each arm started a fresh chronological episode. Without help, 43 answers had the correct place and supporting sentence, while five stayed unknown. With the sourced definition “To journey means to travel,” all 48 had the correct place and supporting sentence. An unrelated definition reproduced the unaided result. All three arms had zero complete answers on the second revision. [Sampling rules](evaluation/nucleus51_confirmation_inputs.json) · [Results and proof audit](evaluation/nucleus51_confirmation_results.json)

## Proof search in a longer story

In bAbI story 64, the last two moves are “Daniel went to the garden” and “John moved to the kitchen.” All ten statements are grounded. The earlier reasoner gathered 1,078 projected facts for “Where is Daniel?”, including 959 facts about kinds. It reached its 1,024-fact limit before finishing the proof. The revised reasoner follows every rule that could establish or contradict the queried predicate and includes its premises and type constraints. In this story that leaves four location facts. “Garden” verifies against the original movements. [Proof search tests](tests/test_query_proof_scope.py)

A third evaluator drew 20 previously unused terminal questions from the English 10k training split. All queried prefixes were disjoint from the earlier 48 stories and both English 1k splits. The same 20 questions were scored in three fresh episodes per story. On the previous revision the verified scores were 2/20 unaided, 0/20 with the matching glossary and 2/20 with the unrelated glossary. The proof-search revision verified **10/20 unaided, 20/20 matched and 10/20 unrelated**. In each unaided or unrelated run, six more locations had support for the correct fragment, and four had no binding. All four stories that depended on the word *journeyed* cited the learned definition and the publisher’s supporting sentence. No arm produced a wrong location. [Frozen selection and controls](evaluation/nucleus51_search_confirmation_inputs.json) · [Independent results and reproductions](evaluation/nucleus51_search_results.json)

On the previous 48, now development data, proof search fully verified 16/48 unaided, 48/48 matched and 16/48 unrelated. On the original 168 it verified 70/168 locations, retained another 65 correct incomplete answers and left 33 open. This revision passed 416 tests and 175 subtests.

## Regression results

The first nucleus revision passed 409 tests and 159 subtests. On the earlier masked prose set, a matching verb glossary recovered 10/19 hidden-verb cases, up from 8/19. Both unrelated-glossary runs recovered 0/19. The counting controls produced 11/13 numeric answers and retained uncertainty in 3/3 underdetermined problems. The unchanged support assessment scored 38/57 with zero supported false controls. The Milestone 51 diagnostic verified all six semantic cases and all four planning stages. [Regression results](evaluation/nucleus51_regressions.json)

## Reproduction

Run from the checkout root. The location evaluator takes the English 1k `qa1_single-supporting-fact_test.txt` from the [bAbI v1.2 archive](https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz) and checks its hash.

```sh
python -m unittest discover -s tests -q
python -m evaluation.nucleus51_eval qa1_single-supporting-fact_test.txt heldout.json
python -m evaluation.nucleus51_confirmation babi_tasks_1-20_v1-2.tar.gz locations48.json
python -m evaluation.nucleus51_search_confirmation babi_tasks_1-20_v1-2.tar.gz locations20.json
python evaluation/transfer55.py . transfer55-local.json
python -m evaluation.native_goal_routes55 goal-routes.json
python -m evaluation.meaning_glosses glosses.json
python -m evaluation.support_goal51 support-goals.json
python -m evaluation.counting_problems evaluation/counting_stories.json counting.json
```

The current episode profile is `grounded-episode/55`. A journal created by the supplied 55 runtime reopened and verified its original answer with the integrated engine. Existing journals retain their original seed. Replay the inputs into a fresh database to adopt the integrated seed or carry an earlier-profile episode forward.
