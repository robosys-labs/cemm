# Independent M113 composition and source-answer review

M113 substantially improves the authored structural diagnostic while making a
smaller, clearly bounded improvement on the unchanged realistic-text corpus.
The new realistic-corpus answers are useful source descriptions with unresolved
meaning or identity. They do not establish unrestricted prose comprehension.

The baseline is the preserved M112 package, checkpoint `187591b`. The final
comparison uses one unchanged runtime after the two review-time scope fixes.
No target answers were taught, no source passages were rewritten, and the
original realistic91 corpus, grader, and core seed are byte-identical to M112.

## Results and what they mean

| Independent measure | M112 | Final M113 |
|---|---:|---:|
| Authored breadth: useful English answers | 12/29 | 24/29 |
| Same propositions through native queries | 12/27 | 22/27 |
| Unsupported-inference controls, English | 29/29 | 29/29 |
| Unsupported-inference controls, native | 29/29 | 29/29 |
| Retained opaque operation with its actual roles | 1/1 | 1/1 |
| Unchanged realistic91 automatic answers | 7/25 | 9/25 |
| Unchanged realistic91 strict answers | 6/25 | 6/25 |
| Realistic91 answers after explicit native review | 8/25 | 10/25 |
| Realistic91 appropriate abstentions | 10/10 | 10/10 |

The breadth diagnostic contains 20 authored cases and 59 probes: 29 answerable
English questions, 29 unsupported-inference controls, and one retained-meaning
probe. Two quantitative descriptions are English readouts only, giving 27
positive native probes. Every final unsupported control is exactly `unknown`
in both interfaces. No partial answer was counted as an appropriate abstention.

The result quality must remain visible:

| Useful answer class | Breadth M112 | Breadth M113 | Realistic M112, reviewed | Realistic M113, reviewed |
|---|---:|---:|---:|---:|
| Closed source agreement | 10 | 20 | 1 | 1 |
| Partial source agreement | 2 | 2 | 5 | 5 |
| Probable interpretation | 0 | 0 | 2 | 2 |
| Partial source description | 0 | 2 | 0 | 2 |

Even closed source agreement is conditional on the source interpretation;
it is not external truth verification. All authored source answers remained
uncommitted. The source texts were preserved, and the checks found no durable
Engine claims, entities, or events created by reading or answering them.

The separate repair-time scope audit passed **21/21**. The main release test
run passed **197/197**, recorded in `tests113_final.txt`. The independent checks
make no performance claim; serial latency evidence is recorded separately by
the main validation report.

## Causal diagnosis

The initial failure was broader than question wording. On M112, only 14 of 42
realistic source units had a lexical native-graph candidate. Of the 17 missed
answerable questions, 16 stopped at `query_meaning_open`, but many corresponding
source propositions were also missing or disconnected from source identities.
Improving the question adapter alone would not supply those propositions.

The main causes, in order of practical impact, were:

1. **Clause and participant boundaries.** Initial temporal modifiers, passive
   constructions, independent coordinated clauses, names with punctuation, and
   attached nominal material could lose the main proposition or leave it tied
   to a temporary reader reference instead of its continuing source identity.
2. **Separate question-construction gaps.** Some source concepts and unresolved
   roles existed but were unavailable to inversion, WH questions, and owned
   measurement questions. Question construction and native proof/readout need
   separate diagnostics.
3. **Expository composition and scope.** Explicit examples, quantified states,
   numeric descriptions, and their owning modality or negation were not
   consistently represented through the shared native constructors.
4. **Genuinely unresolved meanings.** Unknown operations, dimensions, units,
   and complex noun attachments cannot be repaired by guessing a seeded
   synonym. Their participants and restrictions can still support an explicitly
   partial source description.

The final realistic corpus still has 14/42 lexical native-graph units. Its two
new answers use retained partial descriptions, so that count alone does not
measure all useful source structure. The remaining 15 answerable misses divide
into 11 `query_meaning_open` and four `no_native_proof` results.

## Before and after native behavior

| Source or question | M112 observation | Final M113 observation |
|---|---|---|
| “Yesterday a technician checked a router.” | Initial modifier entered the subject span; no usable native proposition. | Past `check` and its actor are available on source identities; present-tense action remains unknown. |
| “A router was checked by a technician.” | Native reader had the correct roles on transient references, without usable source projection. | Active-equivalent past query and “Who checked the router?” both succeed; reversed roles remain unknown. |
| “A technician checks a router, and a child opens a box.” | First clause answered; second retained an existential object without a usable source witness. | Both independent clauses answer on their own source participants; roles do not cross. |
| “Examples of devices include a blixer and a tevak.” | No useful type answer. | Both explicit examples answer through native classification. Reverse classification remains unknown. |
| “The child does not open the box.” after both participants are introduced | Negative action was disconnected from the existing source references. | Negative query is supported and positive query denied on the same references. |
| “Some devices are blue.” | Existential state unavailable. | Native existential state and its English question agree; no universal blue-state conclusion follows. |
| “The zorp of the box is 9 quarns.” | Source quantity unavailable. | Actual answer binding is `Number(9, 'quarns')`, marked `partial_description`; no unit conversion or dimension is learned. |

The repair uses the existing native terms, source graph, reference projection,
proof layer, and partial-description channel. The audit found no new parallel
truth store or benchmark-specific vocabulary changes. An unknown operation's
regular inflection can align two unresolved surface labels, with that dependency
recorded; it does not acquire the meaning of a known operation.

Explicit examples and general inclusion remain distinct. “Containers include
things like handles” does not establish that handles are containers. Modal
examples do not assert a naked subtype. An `or` example list remains a native
disjunction, and mixed coordination does not promote an arbitrarily selected
grouping into independent facts.

## Native review of the unchanged realistic corpus

### The longstanding purpose-grader mismatch

“Why do beavers build dams?” returns the same native purpose on both versions:

```text
intended(cause(beavers,
    property_change(property_of(water, depth), increase)))
```

The frozen string grader expects contiguous `increase depth`, whereas the native
representation separates those roles. It labels this answer `incorrect`; native
review finds a correct probable purpose description. This is neither a new M113
gain nor a factual error. Both raw automatic scores are preserved, and the
reviewed table applies the same correction to both versions.

### The two new answers

| Question | Actual returned native value | Confidence and remaining dependency |
|---|---|---|
| “What surrounds the inner core?” | A `restricted` participant whose subject is `physical_form(liquid, iron shell)`, retaining the stated thickness of 56 miles and the alternate 90 km annotation. | `partial_description`, `source_description`, `ambiguous=true`, `identity_resolved=false`. “It” retains five possible source referents. The answer uses the explicitly conditional inner-core interpretation; `surrounded` remains an unresolved operation. |
| “What is the radius of the inner core?” | Top-level answer binding `Number(149, 'miles')`; the source's alternate 240 km remains an annotation. | `partial_description`, `source_description`, `ambiguous=false`, `identity_resolved=true`. The radius meaning/unit and its conversion are not established by returning the source value. |

Both answers have `conditional_on_interpretation=true`,
`support_verified=false`, and `committed=false`. These are actual returned
bindings, not numbers or nouns found only in an attached source trace. No other
uncredited partial readout was found among the remaining answerable misses.

## Review-time scope defects and independent controls

Two additional defects were found during code review after the first complete
diagnostic run. Their corrections did not change the frozen breadth or original
corpus scores, but they were necessary for semantic correctness:

- A negative measurement with a comma-delimited nominal adjective could negate
  the entire conjunction, including the independently supplied color. Negation
  now owns the numeric predicate. The separate audit checks the native ownership
  of color, negated value, and opaque alternate annotation.
- A present copular adjective such as “closed” could be mistaken for a narrated
  past condition because its spelling resembles a completed verb. A temporal
  subordinate is independently asserted only when decoded scope establishes an
  actual past or occurrence. Separate When/While/As door examples retain both
  present condition and matrix as unasserted.

The 21-check repair-time audit also covers example disjunction, raw quantities
under past/negative/modal/conditional/quoted scopes, opposing descriptions,
competing values, mixed typed and raw measurements, refusal of invented unit
conversions, partial operation inflection, independent source namespaces, and
absence of durable truth or event promotion. This is an authored adversarial
audit assembled during the repair; it is not a blind external benchmark.

## Remaining boundaries

Five authored positive probes still fail:

- In “A technician checks a blue router near a gray door,” the attached nominal
  blocks the action and both independently relevant color answers: three misses.
- “Every glinter is a device” retains a native universal, but the class-level
  `isa(glinter-kind, device-kind)` query does not bridge to it: one miss.
- The owned screen state in “The router's screen is blue” does not consistently
  join the owned-part description to the existing source router: one miss.

The realistic corpus remains substantially harder. Extended narratives,
attributed permissions, complex possession, qualified material descriptions,
and many spending-domain statements still do not produce usable answers. The
system has not inferred unprovided causal meanings, capabilities, locations,
or event consequences from word similarity. Bounded source replay and existing
native proof contracts remain the basis for continuity; this work is not an
arbitrary-language fixed-point solver or a general external fact verifier.

## Frozen specification and receipt integrity

The final breadth manifest hash is:

```text
de23e6b2c0dc1bb863c5fe17528e482310f6cfd9991a2cf6ee0440f4dd726d05
```

Before evaluating a repaired runtime, specification review allowed a legitimate
color denial in the color foil and corrected the owned-part native target to
`part_role(existing_router, screen)` rather than an unrelated flat screen kind.
The owned-part source, English question, and expected outcome did not change.
The final M112 baseline was rerun with the final specification and evaluator.
All reported paired results use that same manifest. The set was subsequently
used for diagnosis during implementation, so its wording is frozen but its
results are not a blind holdout estimate.

The final before/after receipts cover 46 runtime Python/JSON files and all
relevant evaluators. All hashes are unchanged across the refreshed executable
runs, and the breadth and scope-audit runtime hashes match the shared receipt.
The original realistic91 manifest, original grader, and core seed also match
the preserved M112 bytes. Files named `*_pre_scopefix` retain the prior run as
development evidence and are not release validation receipts.

The breadth review independently checks numeric values in returned bindings.
It does not let a number appearing only in a query or source trace count as a
numeric answer, and it does not modify the frozen automatic grades.

## Reproduction and evidence files

Run from the package directory. The M112 comparison uses the same evaluator and
manifest with the preserved baseline selected through `PYTHONPATH`:

```bash
PYTHONPATH=/workspace/scratch/252aa85d9db9/baseline/CEMM_Grounded_Milestone_112 python evaluation/composition113.py evaluation/composition113_m112_rerun.json
PYTHONPATH=. python evaluation/composition113.py evaluation/composition113_rerun.json
PYTHONPATH=. python evaluation/composition113_scope_audit.py evaluation/composition113_scope_rerun.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic113_rerun.json --situated
PYTHONPATH=. python evaluation/composition113_review.py evaluation/composition113_m112_rerun.json evaluation/composition113_rerun.json evaluation/composition113_review_rerun.json
```

Primary final receipts in this directory:

- `composition113_m112.json` and `composition113_repaired.json`: paired raw
  native and English observations, source snapshots, gaps, and automatic grades.
- `composition113_review.json`: unchanged automatic counts, answer quality,
  source integrity, and stricter numeric-binding review.
- `composition113_scope_audit.json`: all 21 scope checks and native evidence.
- `realistic113_situated.json`: unchanged original grader output.
- `realistic113_review.json`: explicit native review, original-score caveat,
  partial-answer metadata, and retained ambiguity.
- `composition113_final_runtime_before.json` and
  `composition113_final_runtime_after.json`: exact runtime, seed, evaluator,
  and manifest fingerprints for the release comparison.
