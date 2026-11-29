# CEMM M35 — conversation and support competence assessment

Frozen runtime profile `grounded-episode/35`. The original runtime hash manifest passed. No seed, code, or lessons changed. This is a small diagnostic, not a randomized holdout, a domain-wide estimate, or a production support-resolution benchmark.

## Domain results

42 cases, 54 turns, 55 source units, 57 selected semantic obligations. First six categories are authored; the last comprises three actual Mozilla forum excerpts and published synthetic support examples (two utterances from a SaaS dataset and a two-turn example from another dataset). Full dialogue comprehension and response quality are not measured by individual obligations. The 4 authored multi-turn dialogues have 15 obligations, 13 passing (12 passing with all current source units grounded).

| Domain | All source words available | Content words available | Verified selected obligations | Verified and current source units grounded |
|---|---:|---:|---:|---:|
| Everyday physical world | 96.6% | 94.4% | 6/6 | 5/6 |
| General conversation | 96.8% | 92.3% | 7/8 | 7/8 |
| Accounts/authentication | 97.1% | 93.8% | 4/8 | 4/8 |
| Device/email support | 94.0% | 88.9% | 6/11 | 4/11 |
| Billing/orders | 93.6% | 87.0% | 7/9 | 7/9 |
| Policies/procedures | 97.8% | 96.0% | 0/6 | 0/6 |
| Published support excerpts | 80.6% | 65.0% | 0/9 | 0/9 |
| Total | 92.3% | 85.2% | 30/57 | 27/57 |

The seed contains 267 kinds, 94 interaction frames, 50 relational contracts, 870 distinct index entries (including inflected forms and function words), 13 frames with explicit effects, 11 with possible changes, and 103,311 bytes of native seed plus English adapter JSON. Counts are not evidence of coverage across English or of operational abilities.

Lexical availability uses the original runtime's `source_coverage` against a pristine engine. Nonfunction coverage excludes words with only recognized grammatical senses; unknown words count in the denominator. Candidate availability is not contextual grounding or correctness. Verified obligation requires a supported native query, Engine.verify, source trace, and no sound support for the paired foil, with mapped foil identity. Native gold does not test natural-language answer generation. The native schema/identity limits are part of this test: 15 positives failed concrete identity binding; 42/57 foil identity mappings were available. Two challenge targets (charge count and error code) lack the proposed direct native relation, and some obligations could have legitimate alternative scoped representations. One foil is supported: the password is interpreted as an actor obliged to access an account. No claim of zero hallucinations. The initial probes over-specified concrete identities for indefinite goals and used the wrong occurrence query (plain action instead of past). The corrected evaluator also checks possession as `has`, empty as its own dimension, and four previously unscored transcript turns. Both initial and corrected receipts are included; the runtime remained unchanged.

Coverage bands: 0–49% 0/1; 50–79% 1/12; 80–99% 0/5; 100% 29/39. These unbalanced purposive groups do not establish a minimum reliable coverage threshold.

## Acquisition experiment

Eight previously unseeded support concepts, target-first then definition, and separate definition-first trial. Six targets with 66.7% initial content-word coverage verify with an open kind; all six reach source status grounded following a plain prose definition and also when the definition precedes the target. The inbox case exposes containment subject-type restrictions (a folder is not a physical container); target-first retention and later grounding status do not guarantee validity or order-independent interpretation. Webmail is treated as a named instance, while the fixed probe expects a generic kind, so its failed probe is partly a representation mismatch. This experiment tests a simple acquired noun, not arbitrary new verbs or multiple unknowns. See context_learning.json.

## Documentation-to-dialogue bridge

Three definition/utterance pairs (workstation/computer/offline, passcode/password/invalid, workspace/digital object/available) were executed in separate fresh engines for both modes. The descriptive mode verified all three taxonomy definitions and attributed follow-up states. The chronological mode verified 0/3 definitions and 0/3 follow-up states; initial content-word coverage of the follow-up remained 50% rather than 100% in descriptive mode. This is a bounded same-session diagnostic, not a cross-session knowledge transfer test. Do not fix it by making all chat descriptive: ordered episodes need actual state, history, and speaker identities. Preserve descriptive knowledge and situated observations as distinct scopes in the existing native substrate, using shared evidence-backed concept acquisition.

## Priority

1. Correct interpretation of source force and role ownership: procedure, prerequisite, reported state, goal, request, capability, obligation and actual occurrence must remain distinct. Include passive requirement controls; independent semantic gold is essential.
2. Support documentation-to-episode knowledge reuse. General definitions should update native concept knowledge, never invent a concrete customer entity/event. Preserve speaker-bound ownership and provenance; avoid duplicating truth stores.
3. Resolve pragmatic first mentions/possessives and plural reference across turns without fabricating IDs. Use an unknown handle if specific identity is not needed; ask if needed for execution.
4. Ground temporal and aspect markers, especially past reset versus current action, now/still/already/after. Distinguish a reported action from a measured outcome. Extend digital containment as a logical inclusion relation, not by treating digital folders as physical containers.
5. Evaluate using actual de-identified customer conversations and matching support knowledge-base documents. Grade issue/goal, affected entities, actions attempted, current state, conditions, next safe action and clarification quality. Keep independent document/dialogue splits. No new sentence-specific rule or LLM dependency in nucleus.

## Reproduce

From a shell with Python 3.10+, point PYTHONPATH at the extracted M35 distribution:

```sh
export PYTHONPATH=/path/to/CEMM_Grounded_Milestone_35
python assess_initial.py initial.json
python assess.py corrected.json
python context_learning.py acquisition.json
python documentation_to_chat.py bridge.json
```

Results include native meanings, source status, gaps, positive/foil results, read timing, coverage spans, and hashes where applicable. No runtime implementation changes are included. `results_initial.json` is preserved solely to disclose scoring corrections. `results.json` is the corrected baseline. Source URLs are recorded beside published excerpts.
