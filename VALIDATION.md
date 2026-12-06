# Milestone 51 validation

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
python -m evaluation.meaning_glosses glosses.json
python -m evaluation.support_goal51 support-goals.json
python -m evaluation.counting_problems evaluation/counting_stories.json counting.json
```

The episode profile is `grounded-episode/51`. An existing Milestone 51 journal retains the seed with which it was created. Replay the original inputs into a fresh database to adopt the new seed or to carry an older-profile episode forward.
