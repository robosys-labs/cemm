# M113 — Broad native comprehension repairs

M113 addresses recurring breaks between source construction, continuous identity,
scope and question construction. It extends the existing unified native layer in
six runtime modules. It adds no semantic store, interpreter, database schema,
dependency or seed vocabulary.

The authored diagnostic improves from **12/29 to 24/29 English answers** and
**12/27 to 22/27 native answers**. All **29 unsupported-answer controls** remain
unknown through both interfaces. The original broader prose corpus improves
from **7/25 to 9/25 automatically graded answers**, with both gains explicitly
partial. General English comprehension remains incomplete.

The baseline is the exact delivered M112 archive, SHA-256
`9fd4af84213ccf39e38c11deab1ce58337789ac42e51463b8acc7b04aafe7863`.
`M113.patch` applies to that checkpoint; it is not a patch against M111.

## Findings and implemented changes

| Failure family | Root cause | Repair and boundary |
| --- | --- | --- |
| Source and question disagreement | Unknown finite predicates could be retained in source text but rejected by inversion or WH parsing. | Both paths reuse bounded native clause boundaries. Subject, object, boolean, modal and passive questions can access supplied roles. Unknown verbs remain unresolved actions. |
| Participants lost during composition | Compound labels, punctuated names and parser-created passive participants did not always map back to source addresses. | Exact source-owned handles and bounded capitalized name spans share one normalization. Unique temporary participant introductions are remapped to existing stream/span identities. Unrelated claims and scoped witnesses remain blocked. |
| Whole-clause failure | One unknown sibling, modifier or marker could prevent a locally complete relation from surviving. | Independent coordinated clauses, source-owned examples and opaque marked operands retain their own native parts. Unresolved attachment remains explicit. |
| Tense lost or invented | Nested descriptive clauses could lose past scope. Surface participles could also be mistaken for past evidence. | Explicit descriptive tense is handled at the shared anchored-clause boundary. Temporal projection requires decoded past/occurrence evidence. A present `is closed` condition stays a condition. |
| Quantifiers restricted to booleans | The quantified-state path rejected typed properties such as color. | Native property construction now supplies boolean or enum values inside existing quantifier binders. No witness is invented and existential scope is preserved. |
| Measurements discarded until ontology completion | An unfamiliar dimension, unit or measured nominal could invalidate a complete supplied value. | Native Number values and their owners survive as unresolved properties. Existing unit contracts still normalize registered values. Unknown units and alternate annotations are retained without conversion. |
| Questions required complete meaning | English queries did not consistently reach the existing native structural readout. | Conversational queries can return explicit partial descriptions, including scoped roles and values. Strict queries still withhold unsupported proof. |

The distinction between a category address and an individual identity is retained.
Descriptions under modality or other nonassertive scopes do not create a concrete
individual merely to make a query succeed. When an individual is source-owned,
learning and correction enrich its existing address rather than replacing it.

### Native source and query construction

The implementation reuses Grounder, native Atom/Form/Ref/Number terms, source
graph alternatives, the existing World and native proof/readout paths. Query
vocabulary is a transient inventory derived from retained source roots. It does
not assert source content or register a new lexical meaning.

Exact compound participants such as `metal container` can be addressed even when
their internal nominal interpretation remains open. Names such as
`Dr. Ada Lovelace` and `P. Q. Stone` retain their punctuation in a shared surface
address. This is source-address recognition, not person classification or global
entity linking. Repeated ambiguous names and arbitrary aliases remain unresolved.

Passive constructions preserve the original actor and patient. Temporary native
parser introductions are accepted only when they can be mapped uniquely onto
the existing source identity mechanism. The mapper removes only its own
introduction effects; it does not allow unrelated mutations to cross the reading
boundary.

### Local composition and scope

An explicit conjunction can preserve independently owned clauses. A recognized
temporal adjunct between shared predicates remains a deferred attachment when
its complete meaning is not available. Unknown prepositional sequences retain
literal marked operands under an unresolved attachment; `from` and `to` alone
do not teach an unknown operation origin/destination roles.

`Examples of a device include a glinter and a blixer` uses existing example and
classification meaning. `Containers include things like handles` retains
inclusion instead of implying that handles are containers. OR remains OR;
mixed coordination that cannot be owned safely remains opaque. A modal or
negative example does not become a positive type assertion.

Past state construction is centralized. Narrated temporal subordinates can keep
their explicitly past assertion alongside the temporal link, without acquiring
a causal interpretation. Present temporal conditions remain conditional even
when a property token is also a participle. A source-relative time such as
`yesterday` remains a relative native address; no calendar date is fabricated.

Predicate negation owns the predicate it modifies. In
`The blue, metal container is not 7 blips in span`, the blue description remains
outside measurement negation. The original past scope, if present, still owns
the clause. Opaque numeric annotations cannot broaden that negation into a
negated conjunction of unrelated descriptions.

## Partial comprehension is an explicit answer contract

```text
A child frints a box.
The box is blue.
```

`What does the child frint?` can return the source-owned box reference as
`partial_description`. `Is the box blue?` independently uses the known color
meaning. Asking in strict mode about the unknown interaction remains unknown.
The question does not define `frints`, infer that it means opening or closing,
or execute an event.

Regular opaque inflections may be aligned conditionally. Their source/query
surfaces and `regular_form_candidate` dependency remain visible. Unknown
irregular forms are not guessed. Source descriptions expose:

- The returned native bindings and exact source roots.
- Original polarity, modality, tense and role ownership.
- Open reference domains and alternative interpretations.
- Lexical dependencies and interpretation requirements.
- `support_verified=false`, `committed=false` and
  `conditional_on_interpretation=true` for partial descriptions.

Independent opposed descriptions produce a source-level conflict. Opposition
that depends on competing identities remains conditional, with both branches
visible and `matches_description=null`. A negative description cannot supply a
positive WH answer. More source knowledge can revise this interpretation through
the existing learning and source-revision lifecycle.

### Measurements before dimension grounding

```text
A glinter is 7 zelts in breadth.
```

`What is the breadth of the glinter?` returns the supplied Number value and raw
unit as a partial description. The reader has not learned the physical meaning
of breadth or the conversion of zelts. A different value or unmentioned dimension
is not supplied by analogy.

Registered dimensions continue through the existing value contract. For example,
`4000 grams in mass` yields `Number(4, "kg")`. In the mixed source
`A box is 7 kilograms in mass. The box is 11 zelts in mass`, the typed 7 kg
answer remains usable. The 11 zelts observation remains separately addressable
as an unresolved property; it does not replace 7 kg or imply 11 kg.

A measured passive participant is returned as its whole native restricted
description. Its property does not escape the owning relationship as a naked
state. Parenthetical alternate quantities are retained as annotations; they are
not asserted unit equalities.

## Paired breadth diagnostic

The 20 authored cases contain 29 positive English probes, 27 matching native
probes, 29 unsupported controls and one opaque-role retention probe. Native
queries bypass English question parsing, separating source/reasoning progress
from adapter progress. The two numeric readouts are English-only probes.

The final manifest hash is
`de23e6b2c0dc1bb863c5fe17528e482310f6cfd9991a2cf6ee0440f4dd726d05`.
Its wording and expectations are identical in the paired M112/M113 receipts.
The diagnostic was authored and used during repair; it is **not a blind holdout,
random external sample or comprehension-score release gate**. The manifest
records the baseline-audit correction to the native owned-part target before
repaired-runtime evaluation. Both paired receipts use the final manifest. The review separately verifies numeric values in returned bindings;
merely appearing in a source trace does not earn credit in that review.

| Measure | M112 | M113 |
| --- | ---: | ---: |
| Correct English answers/readouts | 12/29 | 24/29 |
| Correct direct native answers | 12/27 | 22/27 |
| Closed source agreement among correct English answers | 10 | 20 |
| Partial source agreement | 2 | 2 |
| Raw partial source descriptions | 0 | 2 |
| Unsupported controls, English | 29/29 | 29/29 |
| Unsupported controls, native | 29/29 | 29/29 |
| Opaque role retention | 1/1 | 1/1 |

Every final unsupported control is exactly unknown, rather than an unnoticed
partial positive. Source text remains intact, answers remain uncommitted, and
no durable claims, entities or events are added by the reading cases.

Five positive probes remain unresolved: three from an ambiguous `near`-attached
nominal, one unfamiliar quantified taxonomy statement, and one owned-screen
state. These failures are preserved in the receipts.

## Unchanged broader prose corpus

The original `realistic91.py` grader and manifest remain byte-identical to M112.
The manifest hash remains
`3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.

| Measure | M112 | M113 |
| --- | ---: | ---: |
| Original automatic conversational score | 7/25 | 9/25 |
| Agreement-based score | 6/25 | 6/25 |
| Correct native meanings after separate review | 8/25 | 10/25 |
| Appropriate abstentions | 10/10 | 10/10 |

The two new graded answers are conditional source descriptions:

1. The radius question returns the supplied `Number(149, "miles")`, retaining
   the parenthetical 240 km annotation without asserting conversion.
2. The question about what surrounds the inner core returns the restricted
   liquid iron-shell description, including 56 miles and alternate 90 km.
   The pronoun still has five candidates. The answer explicitly has
   `ambiguous=true` and `identity_resolved=false`; it is conditional on the
   inner-core interpretation.

Both have `support_verified=false` and `committed=false`. They are useful local
readouts, not newly complete world models. The independently reviewed 10 answers
comprise one closed agreement, five partial agreements, two probable answers
and these two partial descriptions.

The historical beaver-purpose answer remains a grader serialization mismatch
in both releases: the native intended causal property change is correct, while
the unchanged grader looks for a contiguous phrase. The separate native review
adds that one answer to each version; it does not change the automatic scores.
All other 15 answerable questions remain unknown. There are no additional partial
readouts hidden outside the credited answers.

## Integrity, continuity and performance

The final active suite passes **197/197 tests in 152.490 seconds**. M113 adds
43 behavioral tests across source composition, source identity, query access and
quantified states; no inherited test assertion is weakened. The repair-time
independent scope audit passes **21/21 checks**, including negation, modality,
quotation, conditional quantities, disjunction, unit isolation, opposition,
source isolation, nominal-modifier ownership and present temporal conditions.
The suite elapsed time includes concurrent diagnostic work; the latency probe
below is separate and serial.

The M112 regression diagnostic retains 17/17 answerable questions, 8/8 required
abstentions and the explicit conflict. Its 20 adversarial checks and three
durable-source tests pass. Learned interaction reuse, compatible/alternate
actors, cold-to-warm correction, reopen and withdrawal match M112. No modeled
consequence becomes an unconditional observation. All 25 primary/protocol
snapshots and the adversarial cases retain zero durable entities/events.

A serial local probe ran three fresh-engine samples per fixture on each exact
version. Engine initialization is outside the measured append/question intervals.
Median times in milliseconds were:

| Fixture | M112 append | M113 append | M112 question batch | M113 question batch |
| --- | ---: | ---: | ---: | ---: |
| Known relation with open sibling (2 questions) | 86.0 | 86.4 | 215.2 | 215.9 |
| Opaque identity alternatives (3 questions) | 82.5 | 67.9 | 1046.0 | 1025.2 |
| Location and identity continuity (2 questions) | 236.1 | 186.5 | 647.7 | 446.5 |

Returned status/evidence profiles are unchanged in these fixtures. The first
case is effectively flat; the other two measured lower medians. Three local
fixtures do not establish general speedups, memory behavior or production
throughput. More complex retained alternatives can still increase work. Raw
samples are in `evaluation/latency113_m112.json` and
`evaluation/latency113_m113.json`; `evaluation/latency113_comparison.json` records
the paired medians and returned answer profiles.

Both seed files are unchanged:

- `core_seed.json`: `36fc038d222d16d1ab98541582dfa441be7ffa8a9fbf0cceedc56f84b99b5285`
- `language_en.json`: `ad6603f1bd500dd96a89117c23d959ce8ca3e809aef2568f2572fd67f7e0c1ef`

`RELEASE_M113.json` records hashes of all 44 Python runtime modules and both seeds.
The independent evaluation records before/after fingerprints around the final
run. The package includes raw receipts, evaluation scripts, the frozen manifest
and an M112-relative patch.

## Remaining limits and operational implications

The retained system is a bounded continuous reader, not an unrestricted language
model. It still lacks general semantic composition for complex modifiers,
relative clauses, ambiguous attachment, unfamiliar quantified taxonomy,
some relationally owned parts, pragmatic directives and broad paraphrase.
Unlearned irregular inflections, global alias resolution, cross-document identity
alignment and arbitrary commonsense implications remain open.

The default source budget remains 32 units with work allowance 512. Situated
reading and durable source IDs remain opt-in. Prefix queries use current learned
knowledge over earlier source text, not a past knowledge snapshot. Reading order
does not generally overwrite contradictory current facts or create event history.

Consumers should keep status, evidence level, dependencies and scope together.
In particular, a newly available English partial answer should not be routed as
a verified operation or complete entity state. This release expands native
comprehension and makes its incomplete parts usable and inspectable; the measured
broader-corpus limits remain explicit.

## Reproduce

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/composition113.py evaluation/composition113_replay.json
PYTHONPATH=. python evaluation/composition113_review.py evaluation/composition113_m112.json evaluation/composition113_replay.json evaluation/composition113_review_replay.json
PYTHONPATH=. python evaluation/composition113_scope_audit.py evaluation/composition113_scope_replay.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic113_replay.json --situated
PYTHONPATH=. python evaluation/dependency112.py evaluation/dependency113_replay.json
PYTHONPATH=. python evaluation/latency112.py evaluation/latency113_replay.json
```

Run the latency probe serially in an otherwise idle environment and against the
exact M112 baseline for comparison. It is a three-fixture local probe, not an
enterprise throughput benchmark.
