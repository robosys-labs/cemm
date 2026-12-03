# CEMM Grounded Milestone 119

Date: 1 December 2026

## Release result

M119 implements shared native construction, source-owned semantic dependencies, qualified partial answering, explicit participant continuity, construction learning targets, reviewed morphology, conditional relational models, and bounded existential selection on the existing unified layer.

The full suite passes: **290 tests in 159.717 seconds**, including all 240 pre-existing tests and 50 new tests. The exact original five-passage evaluation retains all previously accepted answers and gains one qualified partial answer. Development transfer improves from 18 to 26 verified answers out of 35 positive targets, with two additional useful partial descriptions. This is a substantive implementation of the reusable mechanisms in the plan. **The remaining external-prose misses are not solved, and the results do not establish unrestricted comprehension.**

The native `Atom`, `Form`, `Ref`, `Var`, `World`, source journal, reasoner, and correction lifecycle remain the representation and authority for these features. No external parser, language-model fallback, new truth store, or corpus-specific fact list was added. Source interpretation remains distinct from executing an action in the durable World.

The exact starting archive is `CEMM_Grounded_Milestone_118.zip`, SHA-256 `135130ff296db1713358639237c88ae2aecdf2503453bf7dbdae3cc422d95cc6`. Sixteen runtime/data files changed. Existing tests, the original external passages, questions, expectations, and literal grader remain unchanged. The complete source archive includes the final evaluation receipts; the patch contains code, new tests, evaluation tools and manifests, and release documentation.

## Measured outcomes

| Observation | Exact M118 | M119 |
|---|---:|---:|
| Existing regression tests passing | 240 | 240 |
| Additional M119 tests passing | — | 50 |
| Original external positives: literal correct / partial / missed / incorrect | 9 / 1 / 14 / 1 | 9 / 2 / 13 / 1 |
| Original external positives with verified native support | 6 / 25 | 6 / 25 |
| Original external source units retaining a native graph | 18 / 42 | 22 / 42 |
| Authored development positives with verified support | 18 / 35 | 26 / 35 |
| Additional useful partial answers on authored positives | 0 / 35 | 2 / 35 |
| Authored positive targets still missed | 17 / 35 | 7 / 35 |
| Authored main questions with a constructed native target | 35 / 56 | 53 / 56 |
| Authored source units retaining a native graph | 21 / 30 | 27 / 30 |
| Learned interaction transfer positives with verified support | 0 / 2 | 2 / 2 |
| Positive readouts on the combined 33 unsupported controls | 0 | 0 |

The external literal score mixes evidence levels. Its nine accepted answers include six verified answers, one probable answer, and two source-description answers. The unchanged incorrect grade is the beaver-purpose answer's mismatch with the original string grader; it is retained in the score. The new family-capability answer remains explicitly qualified by quantity, location, and attachment uncertainty. It is not a new verified proof.

The authored manifest contains twelve passages with 35 positive targets and 21 main controls, plus one pre-lesson control and two positive/one negative transfer probes. It was frozen before baseline evaluation and final integration. Interim failures were used during implementation, so these are **development transfer observations, not blind held-out accuracy**. Native-graph retention and construction of a native query are structural diagnostics, not proof that all descendants or meanings are resolved.

The final runs preserve source text and the original question schedule. Questioning leaves retained source alternatives unchanged; durable entity, claim, and event counts remain unchanged. Runtime Python/JSON hashes were identical before and after the final evaluation. Evidence: [comparison](evaluation/prose119_comparison.json), [M118 run](evaluation/prose119_m118.json), [M119 run](evaluation/prose119_m119.json), [method](evaluation/PROSE119_METHOD.md), and [test log](evaluation/tests_m119_full.log).

## What changed

### 1. Shared native operands and lexical semantics

`language.py` now provides common lexical-frame and bare-destination constructors. Reading, activation, graph composition, and questions preserve the same role defaults, alternate senses, typed valency, and optional adjuncts. Falling retains its downward direction; explicit endpoints use the motion contract's typed destination. Learned aliases reuse the same lexical defaults.

Activities and selected contents are native operands. `activity_content` wraps a scoped action without asserting its occurrence. `selected_content` preserves a bound free relative such as “what you read.” The separate `facilitate` relation admits an activity or entity subject and a meaning-valued effect; the existing agent-assistance relation keeps its contract. Explicit, implicit, and bare controlled complements retain their controller and scope. Facilitation has no executable effects and does not prove its embedded activity occurred.

Numeric nominals, single participants, qualitative plurality, nested locations, and example lists use the native quantity and description structures. Unknown marked arguments preserve both operands and the marker without inventing its spatial meaning. Mixed noun/activity examples retain opaque members. Modal examples and unresolved inclusion do not become unconditional category membership.

### 2. Dependencies belong to the meaning they govern

Role and dependency records include native subterm paths and source spans. An unresolved modifier on one predicate affects that predicate's descendants; it does not erase an independent conjunct. Known parents retain unknown complements in their native scope. Object coordination is distinguished from predicate coordination, relative restrictions remain attached to their member, and unresolved alternative attachments stay visible. A successfully decoded finite clause after an example list's comma-and boundary returns to the existing scoped coordinator, while activity and relative-nominal examples retain their modal list scope.

Source descriptions now pass native validation and source-ownership checks before retention. Query readout considers interpretations surviving convergence, rejects type conflicts and contextual predictions, and preserves governing modal, negative, reported, conditional, and unresolved-modifier scope. Identity domains are computed across eligible source alternatives before query matching, so matching one candidate does not silently resolve an ambiguous participant.

The compatibility `scope_open` guard remains conservative. There is no global relaxation exposing every provider hypothesis. Existing probable/contextual answers take precedence over a weaker partial description. Returned references carry source-backed labels and provenance while retaining their actual native identity.

### 3. Continuous source identities through incomplete interactions

An explicit positive `a`/`an` operand can bind its native existential to the existing source address. Admission requires one exact noun span, a declared native role, and unanimous ownership across retained choices. The binder traverses positive conjunction, contrast, past, and transparent descriptive qualification. It stops at modal, negative, conditional, quoted/reported, opaque, and nested semantic-role boundaries.

Allocation and rewriting are transactional. Repeated ambiguous spans, competing paths, or exhausted entity budgets leave the original interpretation intact. Receipts preserve both original and rewritten native paths. Source revisions, reopening, and withdrawal reuse or remove the relevant source identities through the existing lifecycle. Query evaluation does not create witnesses.

A separate query-reference fix prevents an opaque nested handle from overriding an independently owned proper-head reference. Appending the unresolved Moon/crust description therefore preserves the previously supported Moon/core question.

### 4. Learning can proceed before the whole clause is known

Reviewed irregular paradigms are available while the base interaction remains unresolved. They preserve tense and lesson evidence; replacement and withdrawal rebuild the mapping. Taught gerunds use the same activity construction as seeded gerunds. A morphological relation alone does not ground an unknown action.

Construction targets identify an uncovered known lexical anchor, the relevant native contract, and its source span even if no whole-clause graph exists. Acquisition can examine relevant explanations through these targets. Successful known anchors do not become requests merely because a sibling action is unknown. Learning needs and clarification can address a missing relation or construction without requiring a fully identified participant.

The existing action-model learner now accepts owned typed relational consequences, including possession and location, as well as supported state consequences. Models retain signed conditions, source provenance, competing alternatives, and the unmodeled action footprint. They transfer to compatible new participants and retract under correction or withdrawal. A conditional model is not a synonym declaration or an executable transition, and its consequence is not asserted as an observed fact.

This remains bounded explicit learning: a rule has one signed consequence atom and one or two distinct typed participant roles. Freer explanatory prose and arbitrary grammar induction remain outside the implemented coverage.

### 5. Questions can select within bounded existential structure

The reasoner can select open answers under supported positive existential structure using eligible explicit typed witnesses. Nested binders, joins, shadowing, and work limits preserve the existing proof rules and verification. Anonymous existential content, hidden alternatives, kinds, and nonfactive branches do not supply invented individual witnesses.

Unsupported quantifier positions retain diagnostic reasons such as `unsupported_open_query` through `World.ask`. Source-backed answer descriptions expose labels, provisional status, and introduction evidence alongside the native references. The original distinction between verified support, probable interpretation, qualified source description, and unknown remains available to callers.

## Concrete end-to-end behavior

For this unchanged authored passage:

> A worker zerns a crate beside a gate and then carries a bag to a room. The bag is blue.

| Question | M119 result |
|---|---|
| What does the worker zern? | Partial source description selecting the crate; `zern` and its marked relation remain unresolved |
| Does the worker carry the bag? | Verified supported |
| Where does the worker carry the bag? | Verified binding to the source-owned room |
| Is the bag blue? | Verified supported |

The worker remains the controller across the unknown first interaction. The bag and room have stable source addresses. A later bag property, reopening the source, replacing the destination, and withdrawing the source are covered by the new tests. No action event is executed in the durable World.

For `Reading a book helps a person glent a topic`, a WH query can return the reading activity as a partial source description. Teaching `Glent means understand.` upgrades that relation to supported while the embedded understanding occurrence remains unknown. Withdrawing the lesson restores the partial answer. The corresponding tests exercise this full lifecycle.

For `One family can build multiple lodges in a single territory`, the conversational capability answer retains `source_single_participant`, `source_location_restriction`, and `spatial_attachment_ambiguous`. It reports `partial_description`, `answer_scope=qualified_source`, `support_verified=False`, and `identity_resolved=False`. Strict querying remains unknown. Removing the modal does not license an occurrence; changing one family to two does not license the same single-participant projection.

## Validation boundaries

The six new test modules cover shared construction and scopes (15 tests), existential selection (11), acquisition and lifecycle (7), scoped coordination (5), source dependencies (7), and source existential ownership (5). Existing behavioral expectations were preserved, including the seven failures that rejected the earlier broad-readout experiment.

The separate readout audit confirms that unresolved carefully/nearly/allegedly modifiers, a predicted heat interpretation, and an ambiguous cup bearer do not become positive bare answers. Existing collective and unknown-group location answers retain their probable status. See [readout audit](evaluation/readout_risks_m119.json).

The supplemental scope audit has twelve fixtures: one actual-event positive and eleven scoped controls. It records no risky English or native positive readout for those eleven controls, and all twelve independent possession facts remain supported. Only four of the eleven controls retain a relevant native source graph, so the other abstentions provide weaker evidence about semantic scope. See [scope audit](evaluation/scope_controls_m119.json).

Likewise, all 33 combined main/before/transfer controls avoid positive readout, but twelve still report `query_meaning_open` (five external, seven authored/before/transfer). Eight external and twenty-one authored/before/transfer controls construct some native target; some of those targets remain unresolved. These counts must not be presented as 33 fully interpreted scope proofs.

## Remaining observed bottlenecks

| Remaining family | Current boundary and next implementation obligation |
|---|---|
| Quoted rabbit narrative and garden permission | Speaker, addressee, group member, permission, and continuing actor are not yet joined into a usable attributed scope. |
| Second facilitation clause | A participant described inside a modal activity cannot simply become an actual witness for the next clause; scoped reference continuity is still needed. |
| Purchase and taking descriptions | Unknown interactions can retain roles, but buy/take meanings and irregular surfaces still require reviewed semantic evidence where absent. |
| Moon material and long relative descriptions | Nested nominal/relative structure, epistemic qualification, and subject continuity still block the relevant answer. |
| Dog falling, opening reason, and returning home | Local constructors improved, but the full actor/possession/intention chain remains incomplete; return also requires history/familiarity evidence. |
| Inclusion and mixed examples | Native illustration is retained; unsupported universal category claims are deliberately not inferred. |
| Generic knowledge/purpose chains | The known facilitation parent can survive, but unresolved spending/prioritization interactions and cross-clause references prevent complete proofs. |
| Conditional or negative-only definite referents | A definite reference cannot borrow an actual witness from a nonfactive introduction. More scoped reference handling is required. |

See [independent findings](evaluation/PROSE119_FINDINGS.md) and [remaining-probe map](evaluation/prose119_remaining.json). The new-source EPA/NOAA/NIST sample from the earlier investigation was not rerun in this release; no M119 improvement is claimed for it. General time/state-history reasoning, unrestricted pronoun resolution, arbitrary relative-clause attachment, and action distributivity were not newly established by this release.

## Performance observations

No search or unit budget was increased. No graph exhaustion occurred in the evaluated cases. The final comparison observed the following cumulative times on a shared host:

| Work | M118 seconds | M119 seconds |
|---|---:|---:|
| Read 42 external units | 5.246 | 7.220 |
| All external question routes | 12.520 | 12.993 |
| Read 30 authored units | 1.977 | 2.271 |
| All authored question routes | 14.665 | 18.862 |

The harness deliberately repeats strict, conversational, literal, and native-target routes. These are single-run workload observations, not a microbenchmark or a speedup claim. M119 constructs 53 authored native targets versus 35, so the harness also executes more native-target checks. Final audits and the regression suite run concurrently on the shared host. The timings cannot establish a production-latency regression or improvement. Revision-aware caching and dependency-local refresh remain performance follow-up work. Existing append/rebase behavior is retained, and the new existential work remains bounded.

## Use and reproduce

The public continuous-reading entry point remains:

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine(diagnostics=False) as engine:
    source = ContinuousMeaning(
        engine, situated=True, relational_composition=True, incremental=True
    )
    source.append(
        "A worker zerns a crate beside a gate and then carries a bag to a room. "
        "The bag is blue."
    )
    answer = source.converse("Where does the worker carry the bag?")
    assert answer["status"] == "supported"
    unresolved = source.learning_needs("worker")
    profile = source.describe("worker")
```

Use `source.ask(question, mode='strict')` when qualified source descriptions are not acceptable as answers. Inspect the answer's evidence level, native proof, bindings, dependencies, and restrictions instead of treating all non-unknown statuses as equivalent.

The release was validated with Python 3.12.14. Run the integrity suite from the extracted project root:

```bash
python -m unittest discover -s tests -q
```

Run the comparison harness with absolute runtime paths. The full archive already contains both original result files; a patch-only installation can generate both through these commands:

```bash
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_118 python evaluation/run_m119.py evaluation/prose119_m118_replay.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/run_m119.py evaluation/prose119_m119_replay.json
python evaluation/compare_m119.py evaluation/prose119_m118_replay.json evaluation/prose119_m119_replay.json evaluation/prose119_comparison_replay.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/audit_scope119.py evaluation/scope_controls_m119_replay.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python evaluation/audit_readout119.py evaluation/readout_risks_m119_replay.json
```

The authored manifest SHA-256 is `990117117b127c5d49232c62f4da049244dbe7871e07cb6d90b9fd937186c416`; the external manifest SHA-256 is `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. `RELEASE_M119.json` records runtime, test, and final evidence hashes. `M119.patch` applies from the M118 project root; `git apply --check M119.patch` can validate the target before application. Patch reconstruction is checked against the release files without modifying the supplied M118 baseline.
