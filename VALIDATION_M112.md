# M112 — Continuous native semantic dependencies

M112 repairs concrete breaks between source identity, native relation candidates,
learned interactions, partial answers and durable reading context. The repairs
use the existing `World`, immutable native terms, graph choices, proof views and
Engine journal. They do not add a separate semantic memory or require a whole
sentence to be resolved before an independently understood part is usable.

The focused, authored diagnostics improve from **11/17 to 17/17 answerable
questions**, preserving all eight abstention controls and the genuine conflict
control. The existing public-source corpus remains **7/25 under its unchanged
automatic grader**. This is a demonstrated dependency repair, not a claim of
unrestricted external-prose comprehension.

## Investigation and repair

| Required behavior | Observed M111 defect | M112 repair and demonstrated boundary |
| --- | --- | --- |
| Retain resolved, partial and unresolved identities continuously | Unknown nouns could remain category handles; repeated introductions were conflated. Ordinary names outside speech could remain kinds. Learning changed source entity IDs because their IDs included the mutable knowledge step. | Source-owned, opaque entities retain independent native addresses. Later classification enriches the existing entity. Reference identity derives from source namespace and mention address, independently of knowledge sequence. Distinct source namespaces remain separate. |
| Learn interactions and use them during reference resolution | An unresolved action could keep only the recent referent. A later acquired interaction model was stored but could not reactivate the compatible earlier entity. | Earlier and recent candidates remain available. Existing acquired conditional models contribute native role evidence and a bounded preference to compatible interpretations. Conditional consequences reuse the native simulator and proof machinery. A model's antecedent is not treated as an exclusive action domain. |
| Identify relevant words and ask consequential questions | Open operations and properties were not consistently associated with their exact source participants. Clarification was largely surface-oriented. | A bounded dependency projection connects identities, roles, source spans, scopes and open meanings. `describe`, identity-filtered `learning_needs` and `clarifications` expose these relationships. Ambiguous roles remain open and do not appear as known interactions. |
| Answer questions without completing the whole entity model | Partial scoped meanings, location witnesses, negative past states and narrated-event questions could be lost between decoding and query projection. | Local native readout retains partial and scoped answers. Copular location arguments use the existing conceptual operand mechanism before source instantiation. Negative past properties preserve their tense. Questions about described past actions return source-backed meaning without executing events. |

### The attention comparison was discarding valid candidates

One foundational defect was an identity-registry comparison that also compared
mutable mention-recency fields. Merely considering an older entity updated its
attention timestamp in the candidate world. That change could make the decoder
reject the candidate as if it had created or modified an entity. The most
recent entity consequently survived when a valid earlier interpretation did not.

The comparison now checks identity-bearing information separately from mention
recency. Attention can change while the same native entities remain intact.
Learned interaction evidence can therefore influence an existing alternative
instead of trying to recover an interpretation that has already disappeared.
Attention weights remain uncalibrated preferences, not factual probabilities.

### Source identities and category knowledge are separate

The source binder can retain an entity whose category is not yet grounded.
Negating a property does not erase its independently mentioned owner. Later
positive type evidence can enrich that same identity and reopen compatible
roles. Generic classifications remain category statements: the repair also
prevents initial capitalized plurals such as `Lodges are ...` from being
mistakenly committed as fresh proper names.

This is bounded source interpretation. Arbitrary aliases, descriptive names,
cross-document identity matching and every generic-versus-instance ambiguity
are not solved.

## Before and after examples

### Two unfamiliar entities remain distinct

```text
A norvel is blue.
A norvel is gray.
It is warm.
```

M111 retained no source-local norvel instances. The two qualified warmth
questions were unavailable. M112 retains two native entity references. The gray
norvel is the preferred warmth interpretation, returned as **probable**; the
blue norvel's warmth remains unsupported. The alternative reference is retained
and clarification can ask which entity `it` denotes. Neither entity acquires
the category `device` merely because a familiar category would be convenient.

An exact native reference can be inspected independently. A label-only
`describe('norvel')` raises an ambiguity instead of silently merging the two.

### A learned interaction reopens an earlier actor

```text
A machine is blue.
A box is gray.
It frints food.
```

Acquire this explanatory source through the existing source-learning interface:

```text
If a machine frints food, the food becomes cold.
```

M111 stored the explanation, but its unresolved source operation remained bound
to the recent box category and yielded no reusable operation dependency.
M112 retains machine and box interpretations. The machine interpretation can
reuse the conditional model with the exact already-held source entity reference,
native role-type evidence and the model's provenance. The box interpretation
remains open.

The effect is conditional on both the hypothetical operation and its reference
interpretation. It does not assert that the food is cold, establish that only
machines can frint, learn a synonym for `frints`, or execute an event. Correcting
the explanation to `warm` replaces the earlier cold consequence. Reopening
retains the corrected model; withdrawing its source removes the consequence.

### Location, property and action belong to the same entity

```text
A box is in a room.
It is blue.
A child opens the box.
```

The old copular location path rejected the scoped indefinite place before a
native location relation could be retained. M112 returns the source-local room
reference for `Where is the box?`, using closed native agreement. The box's blue
state is explicitly probable because it depends on pronoun interpretation.
The child's opening relation is supported. The room is not reported as blue.

### Past negative state stays in the past

```text
A box was closed.
A child opened the box.
The box is open.
```

M111 normalized `closed` into a negative open-state term and lost its past
wrapper. It consequently conflicted with the current open state. M112 retains
the past negative state and answers all three diagnostic questions: current
open state, historical closed state and who opened the box. These are source
descriptions; no world event is executed to obtain the answers.

By contrast, `A box is open. The box is closed.` remains a conflict. Reading
order alone does not impose a general last-write-wins policy on contradictory
current assertions.

## Identity-focused inspection and durable reading

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine('knowledge.sqlite', diagnostics=False) as engine:
    reader = ContinuousMeaning(
        engine, situated=True, incremental=True, source_id='support-session-1'
    )
    reader.append(
        'A child opens a box and daxes the box. '
        'A machine frints food. The box is blue.'
    )
    box = reader.describe('box')
    needs = reader.learning_needs('box')
    questions = reader.clarifications('box', final=True, limit=2)
    answer = reader.converse('Is the box blue?')
```

The box and child expose the unresolved `daxes` interaction; the machine exposes
`frints`. Asking about the box does not substitute the machine's missing word.
Teaching `Daxes means closes.` removes the resolved box question while leaving
the machine's unresolved interaction available. `final=False` suppresses
clarification while more source context is expected.

Passing `source_id` opts into durable source text in the existing Engine
`episode_log`. Reopening the Engine and constructing the reader with the same
source ID restores its text and reconstructs its native interpretation; the
caller need not append the source again. Candidate worlds are not serialized as
facts. Distinct source IDs use distinct entity namespaces, and ephemeral readers
also receive separate namespaces.

`replace(text)` revises that source and `withdraw()` removes its active text.
Independent learned explanations and other reading sources remain intact.
Stale replacements are rejected rather than overwriting newer source revisions.
Known source-budget violations are rejected before a persistent write, preserving
the previous usable source.

The `at=` argument on reading queries and descriptions selects a **zero-based
source-unit prefix**. It excludes later source text, but interprets the prefix
using the **current Engine knowledge**. It is not an exact snapshot of what the
system knew at that earlier time.

## Validation receipts

The authored manifest is unchanged between the paired runs:
`cefdc9f482a5385a40b95ba6a392af1c8f9c89e202697ebfbc13d800c6271556`.
These eight diagnostic passages include one conflict control and are **not a
blind external benchmark or a release score gate**.

| Measure | M111 | M112 |
| --- | ---: | ---: |
| Authored answerable questions | 11/17 | 17/17 |
| Closed-agreement answers in that diagnostic | 9 | 13 |
| Partial-agreement answers | 1 | 1 |
| Probable answers | 1 | 3 |
| Appropriate abstentions | 8/8 | 8/8 |
| Genuine conflict preserved | 1/1 | 1/1 |

Additional independent checks passed: **20/20 adversarial checks**, comprising
eight positive continuity checks and twelve unsupported-answer controls;
**3/3 durable-source tests**, including reopen without source resubmission,
stable references, separate namespaces, withdrawal isolation, stale-write
rejection and atomic budget failure.

Final active integrity suite: **154/154 passed in 107.050 seconds**. The release adds 29 behavioral tests. One inherited destination assertion now checks the returned entity's native room type, replacing an implementation-specific expectation that its reference name must be the category label `room`; its semantic requirement and scope checks are retained.

### Existing public-source corpus

The original manifest remains
`3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`.
Both versions return **7/25 automatically scored conversational answers** and
**6/25 agreement-based answers**, with **10/10 appropriate abstentions**. There
is no measured gain on that broad sampled corpus.

An independent native-term review found that the grader's historical
`incorrect` result for `Why do beavers build dams?` is a serialization mismatch,
not a wrong meaning. Both versions return the source-backed probable purpose:

```text
intended(
  cause(beavers,
    property_change(property_of(water, depth), increase)))
```

The grader searches for a contiguous phrase such as `increase depth` in JSON,
whereas the native graph stores the direction and owned property separately.
Counting this reviewed answer gives **8/25 on both versions**, comprising one
closed-agreement answer, five partial-agreement answers and two probable answers.
The frozen grader was not altered. `evaluation/dependency112_review.json`
preserves the exact before/after native terms and separates machine scores from
this semantic review.

Closed agreement describes an interpretation-level native answer. It does not
certify that an external source is true, and it does not require or imply full
understanding of the surrounding passage.

## Runtime cost

A serial local probe ran each case three times in fresh engines, using the same
source and questions against M111 and M112. Median times below include the
complete conversational query path, not just the native proof lookup.

| Passage | M111 read | M112 read | M111 question batch | M112 question batch |
| --- | ---: | ---: | ---: | ---: |
| Known entities with an unknown action (2 questions) | 107 ms | 84 ms | 297 ms | 217 ms |
| Two opaque identities and an ambiguous pronoun (3 questions) | 54 ms | 78 ms | 181 ms | 1,058 ms |
| Location continuity (2 questions) | 102 ms | 182 ms | 256 ms | 490 ms |

The previously missing/incorrect cases now retain more identities and candidate
branches, and the ambiguous query path performs additional native projections
and proof searches. These are not equal-answer-quality comparisons: M111 often
abstained or lacked the source relation. Nevertheless, the added runtime cost is
real; no general speed improvement is claimed. The profile remains bounded,
and ambiguity-heavy throughput is not production-qualified. Reproduce with
`evaluation/latency112.py`; raw runs are in `evaluation/latency112_m111.json` and
`evaluation/latency112_m112.json`.

## Scope and remaining limits

- The situated reader remains opt-in. Durable reading additionally requires an
  Engine and an explicit `source_id`.
- The default search allowance is 512 work units; dependency projection and
  helper searches are also bounded. The reader accepts at most 32 source units,
  with 4096 characters per unit. Resource limits remain explicit rather than
  silently claiming complete convergence.
- Revisions reuse existing refresh/replay machinery. This release does not
  establish an arbitrary, globally incremental dependency fixed point.
- Source namespaces intentionally do not deduplicate identities across
  unrelated documents. Stable references cover retained source addresses,
  append, learned-knowledge rebase and reconstruction; arbitrary textual
  rewrites are not guaranteed to preserve mention addresses.
- General nested grammar, implicit audiences, unrestricted aliases, complex
  temporal reasoning and broad world knowledge remain limited. The unchanged
  external-corpus result is a material limitation.
- Old Engine logs remain readable. Logs containing the new `reading_source`
  operation require the M112 implementation; older interpreters cannot consume
  those new operations.
- No new seed knowledge, external parser, LLM, runtime dependency or parallel
  truth store supplies these results. Partial interpretations, unknown meanings,
  conflicting claims and conditional consequences remain explicit.

## Reproduce

```sh
# Paired authored diagnostics; use the same manifest/script for both packages.
PYTHONPATH=/absolute/path/to/M111 python evaluation/dependency112.py evaluation/dependency112_baseline.json
PYTHONPATH=. python evaluation/dependency112.py evaluation/dependency112_repaired.json

# Independent durability and scope/identity controls.
PYTHONPATH=. python evaluation/dependency112_persistence.py -v
PYTHONPATH=. python evaluation/dependency112_adversarial.py evaluation/dependency112_adversarial.json

# Original observational public-source evaluation, unchanged.
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic112_situated.json --situated

# Active semantic-integrity tests.
PYTHONPATH=. python -m unittest discover -s tests -v
```

Primary receipts are `evaluation/dependency112_baseline.json`,
`evaluation/dependency112_repaired.json`,
`evaluation/dependency112_persistence.log`,
`evaluation/dependency112_adversarial.json`,
`evaluation/realistic112_situated.json` and
`evaluation/dependency112_review.json`. The review receipt records runtime file
hashes for the final coherent independent validation run.
