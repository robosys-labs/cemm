# CEMM Grounded Milestone 120

Date: 1 December 2026

## Release result

M120 repairs native construction and dependency handling for interrupted predicate phrases, nested illustrated relatives, named participants with unresolved descriptions, personal references to living participants, explicit marked roles, and locally unresolved nominal members. It continues to use the existing native terms, World, source journal, dependency graph, reasoner, and acquisition machinery.

The unchanged original Moon passage now produces a useful qualified answer where M119 returned unknown. The original external literal result changes from **9 correct / 2 partial / 13 missed / 1 incorrect** to **9 correct / 3 partial / 12 missed / 1 incorrect**. Verified native support remains **6 of 25** positive targets. The new answer preserves unresolved identity and qualifier comparison; it is not a new verified material claim.

The six additional continuous development passages improve from **15 verified + 2 probable + 3 missed** to **15 verified + 4 probable + 1 matching partial** across 20 positive targets. These passages were frozen before baseline evaluation, but their failures informed implementation. They are development transfer observations, not blind accuracy or evidence of unrestricted comprehension.

The full regression suite passes: **305 tests in 169.159 seconds**. All 290 pre-existing test cases pass. One construction-retrieval fixture was updated because its original source now constructs successfully; its assertions remain unchanged, and the successful original source has a new regression test. Fifteen new tests cover the repaired dependencies, scope controls, learning, persistence, correction, and withdrawal.

The exact starting archive is `CEMM_Grounded_Milestone_119.zip`, SHA-256 `e793b010459f76aa69841456ba9c79ce538227abead59b29705d452528d77d0a`. Eleven runtime/data files changed. No external dependency, parallel interpreter, new truth store, database schema, or search-budget increase was introduced. The original external passages, questions, expectations, and literal grader remain unchanged.

## Measured outcomes

| Observation | Exact M119 | M120 |
|---|---:|---:|
| Existing regression tests passing | 290 | 290 |
| Additional M120 tests passing | — | 15 |
| Original external positives: literal correct / partial / missed / incorrect | 9 / 2 / 13 / 1 | 9 / 3 / 12 / 1 |
| Original external positives with verified support | 6 / 25 | 6 / 25 |
| Original external source units retaining a native graph | 22 / 42 | 23 / 42 |
| M119 development positives with verified support | 26 / 35 | 26 / 35 |
| M119 development additional useful partial descriptions | 2 / 35 | 2 / 35 |
| M119 development positive targets still missed | 7 / 35 | 7 / 35 |
| Existing taught interaction transfer positives with verified support | 2 / 2 | 2 / 2 |
| Fresh M120 development positives: verified / probable / matching partial / missed | 15 / 2 / 0 / 3 | 15 / 4 / 1 / 0 |
| Fresh source units retaining a native graph | 16 / 17 | 17 / 17 |
| Fresh main questions with a constructed native target | 30 / 33 | 33 / 33 |
| Fresh lifecycle positives with verified support | 4 / 4 | 4 / 4 |

The unchanged incorrect external literal grade remains the earlier beaver-purpose mismatch with the original string grader. It is retained rather than rescored. A native graph is a retained interpretation, not proof that every leaf or participant is resolved. The original Moon sentence has seven retained native alternatives, so its additional graph coverage must not be presented as unique identity resolution.

Final runs preserve source text and question schedules. Querying leaves source alternatives unchanged. Durable entity, claim, and event counts remain unchanged. Runtime Python/JSON hashes match before and after the full suite and final evaluations. Source replacement, reopening, and withdrawal retain or retract identities through the existing source lifecycle.

Evidence: [legacy comparison](evaluation/prose120_legacy_comparison.json), [fresh comparison](evaluation/prose120_fresh_comparison.json), [method](evaluation/PROSE120_METHOD.md), [independent findings](evaluation/PROSE120_FINDINGS.md), and [full test log](evaluation/tests_m120_full.log).

## Implemented behavior

### 1. Native predicate phrases survive local qualification

The shared native predicate constructor recognizes a declared phrase interrupted by a bounded unknown adverbial modifier. For example, `is most likely made of` retains the existing `composed_of` operation under an opaque native fragment owning the exact words `most likely`. The source span stays attached to that fragment. It does not map likely to possibility, discard the qualifier, or assert the embedded material relation.

Source and query construction share this path. Declared phrases are matched longest first. The only new phrase entries are `is made up` and `are made up`, both reusing the existing material-composition contract. This is lexical construction support, not a new domain fact about the Moon or minerals. Unsupported modifier shapes remain open.

### 2. Recursive operands retain their own unresolved members

Conceptual `like` illustrations and comma-relative descriptions use the existing `illustrated`, `restricted`, and collection structures. The relative clause stays attached to the complete described operand. Illustrations do not imply universal class membership or automatically distribute a relative property across every example.

An explicitly delimited nominal list can retain an unknown compound as `unresolved_nominal` without erasing its known siblings or parent relation. In the original Moon passage, `oxygen atoms` remains unresolved inside the inner material collection. Its final word is recorded as a revisable head candidate, with no asserted `oxygen atoms → atoms` edge.

Graph-owned pending nominals now appear in `learning_needs()` through the existing category-learning mechanism. The target preserves the source unit, exact span, native identity, expected category, attachment, and explicitly unasserted candidate head. The target is an invitation to supply missing meaning, not evidence that the missing meaning is known.

### 3. Named and living participants remain continuous

An explicit lowercase descriptive prefix can qualify a proper name without replacing its identity with a compound category. `old Dr. Kemi` retains the exact named bearer plus an unresolved property restriction. Stable source addressing rewrites the same bearer through both the head and its condition. The title supplies no personhood, and the adjective is not asserted. Non-head modifiers such as alleged do not receive this ordinary bearer treatment.

Personal references consistently use the existing living-thing domain across native parsing, semantic convergence, conversational questions, and delayed operation-role refinement. The seed adds the general disjoint relationship between living things and inanimate things. This excludes independently known inanimate candidates while allowing a dog to be a candidate for he. Multiple living candidates stay ambiguous; neither gender nor personhood is inferred.

Resolved personal references record their actual binding in interpretation metadata. Independent native reuse accepts such a binding only when it points to a fresh, explicitly named participant owned by the same positive native root. External recency resolution still requires the existing explicit reference-alternative path. A pronoun inside an opaque or nonfactive descendant cannot independently introduce a participant.

Scoped possessives retain a native `possessed` description or reuse a uniquely evidenced member. They do not create an owned witness or assert possession. The original Rabbit compound constructor now keeps basket and her umbrella in one object collection and retains a separate unresolved continuation for the baker's location. The full narrative prefix still has competing possible owners; the constructor improvement does not settle that competition.

### 4. Explicit role markers constrain known lexical valency

When a complete native lexical pattern matches its declared markers and role order, those markers constrain role allocation. `He carries the box to a room` therefore cannot acquire an equally closed alternative in which room is the carried object and box is the destination. Unknown senses, incomplete patterns, unresolved scope, and chronological simulation retain their existing alternative-generation rules.

An independently decoded first conjunct can also survive an unread shared continuation. The native controller remains attached to both the known predicate and the local open fragment. Modal, negative, conditional, and attributed scope still govern the whole construction where appropriate.

### 5. Partial answers expose source restrictions

Conversational readout can address the exact source-owned bearer of a native restriction while carrying that restriction in the answer. It can also match the head of an illustrated or restricted nominal while preserving the complete operand as a condition. These projections do not alter strict proof rules or write new claims.

A query using likely may retrieve source content qualified by most likely or least likely when the modifier words share an exact suffix. This is deliberately a source-description comparison. It returns `matches_description=None`, `ambiguous=True`, `support_verified=False`, and the exact query/source modifiers. It does not establish that either qualifier entails the other. A bare unqualified query does not receive that match.

The original question `Is the mantle likely made of minerals?` now returns `partial_description`, `answer_scope=qualified_source`, `identity_resolved=False`, and `matches_description=None`. It exposes the exact most-likely qualification, the mineral examples and relative description, and the live identity alternatives. `Is the mantle made of minerals?` remains unknown.

## Concrete integration checks

| Continuous source or intervention | Result |
|---|---|
| `A dog has a box. He goes home.` | Dog's continuation is supported; box's is unknown; dog/person classification is unknown. |
| `A dog has a box. He carries the box to a room.` | Destination query is supported; the reversed native object/destination query is unknown. |
| `old Dr. Kemi has a box. She goes home.` | Named identity and continuation survive reopening, correction, and withdrawal. |
| `old Dr. Kemi took a basket and her umbrella.` | Native partial query retains the object collection and exact owner; ordinary possession of the umbrella stays unknown. |
| Unknown conditional action followed by independent dog/box classifications | Personal result participant can be refined by native type incompatibility; removing those classifications reopens it. No actual effect or lexical meaning is admitted. |
| Known first conjunct followed by unread shared location | First relation remains usable; unresolved continuation is retained locally. |
| Qualified material source corrected from iron to wood | Old partial answer retracts, new source description appears, bare material remains unknown; withdrawal removes both. |
| Attributed modified-bearer possession | Neither native nor conversational bare possession is supported. |

The three new modules contain six narrative/learning tests, five recursive-prose tests, and four cross-layer dependency tests. The first full run exposed one regression and one obsolete fixture. Shared-continuation recovery was hiding a typed unresolved object; that regression was repaired and its existing test passes unmodified. The construction-retrieval fixture changed from `Knowing your spending can help you prioritize.` to `Knowing your spending can help you.` because the explicit-effect source now constructs a native facilitation parent correctly. All retrieval assertions remain intact on the still-open implicit-effect source. A new test verifies the original source retains its parent, has no unnecessary help target, keeps prioritize as an action-learning target, and asserts no possession.

## Scope and evidence controls

All **50** unsupported English controls avoid positive readout: 33 inherited external/authored/before-lesson/transfer controls, 13 fresh main controls, and four fresh lifecycle controls. This is not 50 fully interpreted scope proofs. **Fifteen** still report `query_meaning_open`: 12 inherited, one fresh main, and two lifecycle probes.

Six additional manually constructed native negative controls remain clear; all three relevant fresh source clauses now retain a native graph, compared with two in M119. The three independent positive facts remain verified. These manual controls are not additional English comprehension successes. See [native scope audit](evaluation/native_scope120_m120.json).

The prior twelve-fixture scope audit remains clear: eleven scoped negative controls produce no risky English or native positive readout, the actual-event positive remains supported, and all twelve independent possession facts remain supported. Several negative fixtures still lack a relevant source graph, so their abstentions are weaker evidence. The seven prior readout-risk fixtures retain their expected outcomes. See [scope audit](evaluation/scope_controls_m120.json) and [readout audit](evaluation/readout_risks_m120.json).

## Performance observations

No graph exhaustion occurred in the evaluated passages and no search budget increased. The original external corpus gains seven retained alternatives, all from the newly retained Moon unit; this is a real increase in the work represented, not an identity-resolution gain.

| Workload | M119 seconds | M120 seconds |
|---|---:|---:|
| Read 42 original external units | 7.220 | 7.783 |
| All original external question routes | 12.993 | 16.074 |
| Read 30 inherited authored units | 2.271 | 2.299 |
| All inherited authored question routes | 18.862 | 18.884 |
| Read 17 fresh units | 1.521 | 1.360 |
| All fresh question routes | 21.324 | 16.423 |

These are single-run observations on a shared host, with evaluation and tests running concurrently. The harness repeats strict, conversational, literal, and native-target routes; some newly decoded targets add work. The measurements neither establish a production speedup nor rule out a latency regression. Dependency-local refresh and caching remain separate performance work.

## Remaining observed bottlenecks

| Family | Remaining implementation need |
|---|---|
| Full Rabbit narrative | Preserve and refine owner alternatives across attributed speech, group members, and possessive descriptions; obtain actual evidence before equating Mother with Mrs. Rabbit. |
| Complex Dog event chain | Compose the nested snapped/open/fell clauses, possessive body-part ownership, purpose, and tense without inventing events or using stronger return semantics for go. |
| Novel taking/purchase interactions | Learn the missing relation and irregular-form evidence separately; unknown roles alone do not supply a take/buy meaning. |
| Qualified material descriptions | Learn qualifier meaning and refine identity alternatives without stripping the source's epistemic scope. |
| Compound nominal meaning | Acquire the relation between a modifier and candidate head; retaining a bounded compound is not understanding it. |
| Generic knowledge and purpose chains | Retain scoped participant continuity through modal activities and unknown interactions. |
| Inclusion and examples | Preserve illustrated or existential domains until explicit evidence licenses classification or distribution. |

The unchanged original corpus still has twelve literal misses, three partial answers, and one incorrect string-graded answer. The inherited authored corpus still has seven positive misses. The external EPA/NOAA/NIST sample from the earlier investigation was not rerun; no gain is claimed for it. Unrestricted pronoun resolution, arbitrary grammar induction, general state-history reasoning, and complete broad comprehension are not established by this release.

The next priority remains bounded source-owned reference alternatives across nested scopes and dependent clauses, with unchanged-source tests. Generic category learning can exclude proven incompatible owners; it cannot choose among otherwise legitimate living characters without further evidence. [Residual evidence](evaluation/prose120_remaining.json) records the actual remaining questions and retained structures.

## Reproduce and apply

Use the existing `ContinuousMeaning` API. Strict `ask` and native `ask_meaning` remain separate from qualified conversational descriptions.

```bash
python -m unittest discover -s tests -q
PYTHONPATH=. python evaluation/run_m120.py evaluation/prose120_replay.json --suite legacy
PYTHONPATH=. python evaluation/run_m120.py evaluation/fresh120_replay.json --suite fresh
PYTHONPATH=. python evaluation/audit_native_scope120.py evaluation/native_scope120_replay.json
PYTHONPATH=. python evaluation/audit_scope119.py evaluation/scope120_replay.json
PYTHONPATH=. python evaluation/audit_readout119.py evaluation/readout120_replay.json
```

The full archive contains source, historical files, new tests, and all final raw evidence. `M120.patch` applies to the exact M119 archive and includes the runtime, tests, evaluation scripts/manifests, and release documentation; the large raw evaluation JSON files are in the full archive. Patch application is checked on a fresh extraction, and reconstructed runtime and pre-existing tests are byte-compared with the release.

[RELEASE_M120.json](RELEASE_M120.json) records runtime, test, and evidence hashes. `M120_Artifact_Manifest.json` records the archive, patch, and report checksums and patch verification receipt.
