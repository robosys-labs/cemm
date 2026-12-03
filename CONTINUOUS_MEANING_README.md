# M113 — English access to partial native descriptions

The continuous reader now uses the same bounded native participant and clause
construction for more source sentences and questions. An unfamiliar action can
retain its participants and be queried before its meaning is learned:

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine(diagnostics=False) as engine:
    reader = ContinuousMeaning(engine, situated=True, incremental=True)
    reader.append("A child frints a box. The box is blue.")
    role = reader.converse("What does the child frint?")
    assert role["status"] == "partial_description"
    assert role["conditional_on_interpretation"]
    assert not role["support_verified"]
    assert not role["committed"]
    print(role["bindings"])
    print(role["source_interpretations"])
    print(reader.learning_needs("child"))
    assert reader.ask("What does the child frint?")["status"] == "unknown"
```

`bindings` contains native values owned by retained source interpretations.
`source_interpretations` preserves the source roots, scope, role bindings,
lexical dependencies and interpretation requirements. A regular-form match
between `frint` and `frints` remains a lexical dependency; it does not teach a
verb frame. Unlearned irregular forms have no guessed equivalence.

For boolean partial readouts, `matches_description` is true for a matching
source description, false for only an opposing description, and null when both
interpretations remain. Independent opposed descriptions can return
`status="conflict"` with `evidence_level="source_description"`. If that opposition
depends on competing identities, the answer remains conditional and exposes
`conflict_conditional_on_interpretation`. Consumers must inspect evidence and
scope fields as well as status. No partial answer certifies external source
truth or executes a source action.

## Supplied measurements without dimension knowledge

For `A glinter is 7 zelts in breadth.`, the question
`What is the breadth of the glinter?` returns the native `Number(7, "zelts")`
as a partial description. The original unit and property surface are retained;
no dimension or conversion is learned. Registered dimensions and units still
use the native value contract: `4000 grams in mass` yields `Number(4, "kg")`.
An independent raw-unit observation does not erase an already typed value.

Parenthetical alternate quantities remain source annotations. A restricted
participant such as `a metal shell 7 zelts thick` can be returned as the whole
native nominal description. Its nested measurement is not independently
asserted outside the relation that owns it.

## Scope, identity and coverage

Exact multiword participants and capitalized names with abbreviation punctuation
share source/query addresses. Active and passive wording preserve the same
roles when the native relation is available. Explicit past remains past;
relative times such as `yesterday` retain source-relative addresses without
inventing a date or event. Present participial states inside temporal conditions
do not become historical observations.

Explicit category examples can yield source-backed classification. Ordinary
inclusion, disjunctive alternatives, modal examples and negated examples retain
their scope. Quantified lexical states reuse native binders; existential
descriptions neither become universal facts nor select an arbitrary individual.

General modifier attachment, unfamiliar quantified taxonomy, some owned-part
states and broad pragmatic paraphrases remain incomplete. All M112 source
identity, learning, clarification and persistence APIs below remain available.
See [VALIDATION_M113.md](VALIDATION_M113.md) for exact measured coverage.

---

# M112 — Identity-local understanding and revisable source sessions

The situated profile uses stable, document-owned native entity references even
when their category, action or property is unknown. It retains alternative
reference bindings and scopes. Attention updates alone do not invalidate a
successful semantic interpretation or question.

## Inspect an identity without requiring full grounding

```python
profile = reader.describe("box")
# profile: reference, roles, scoped roots, source_units, open_dependencies,
#          history, learning_needs, and explicit conditional/open markers.
needs = reader.learning_needs("box")
questions = reader.clarifications("box", final=True, limit=2)
assert reader.clarifications("box", final=False) == []
```

Names/labels must identify one candidate; use the returned native `Ref` (or its
encoded form) to select one of several same-label entities. `describe` is a view
of retained interpretations, not proof that every listed candidate is true.
Ambiguous roles remain conditional. `known_interactions` in clarifications
contains only locally agreed meanings. The dependency projection is derived from
existing native roots and source addresses, not stored as a second knowledge base.

## Learn an interaction and reconsider its participants

```python
reader.append("A machine is blue. A box is gray. It frints food.")
reader.acquire([{
    "id": "manual",
    "text": "If a machine frints food, the food becomes cold."
}])
result = reader.inspect()
print(result["consensus"]["operation_dependencies"])
print(result["consensus"]["semantic_dependencies"])
```

Use this example in a fresh source. The learned conditional can support the
machine interpretation and its hypothetical consequence while preserving the
box alternative. A conditional about machines does not establish that only
machines can perform that action. No cold state, actual event or lexical
synonym is automatically asserted. Correction and withdrawal reuse the existing
source learning lifecycle and invalidate dependent interpretations.

## Ask for supplied roles of an unknown relationship

For a reader containing `A child opens a box and daxes the box.`:

```python
from cemm_grounded import Var, atom
from cemm_grounded.model import decode

child = decode(reader.describe("child")["reference"])
question = atom("unresolved_action", surface="daxes", subject=child,
                object=Var("answer", "entity"))
answer = reader.ask_meaning(question)
```

For a source such as `A child opens a box and daxes the box.`, this returns a
`partial_description` of the supplied object. It preserves source evidence and
reference alternatives; it does not claim the unknown operation was understood.
Unfilled answer roles remain unknown. Queries must preserve a source's modal,
negative, quoted or conditional scope. Strict mode does not promote this
structural readout to a proof. M113 extends English WH access to bounded
unfamiliar-verb constructions, as described above; native role queries and
`describe` continue to expose the retained meaning directly.

## Persist, revise and inspect a source prefix

Construct an attached reader with `source_id="case-001"`. Reopening the same
Engine and reader ID restores the source without another `append`. Separate
reader sources have separate identity namespaces. Appending and learned-knowledge
revisions preserve existing source handles. Whole-source replacement preserves
handles at unchanged mention addresses; arbitrary insertions/reordering are not
an entity alignment algorithm.

`reader.replace(text)` and `reader.withdraw()` retain revision history in the
existing journal. Invalid source size/unit budgets are rejected before saving.
A stale sibling reader cannot overwrite a newer source revision silently.

`reader.converse(question, at=0)`, `reader.ask_meaning(node, at=0)` and
`reader.describe(ref, at=0)` rebuild the source prefix using current learned
knowledge. This is a source-position view, not an earlier knowledge-revision
snapshot. Explicit past states remain past; separate contradictory present-state
statements remain conflicting. A narrated past relationship can answer a textual
role question without being recorded as an executed native event.

The reader remains bounded to 32 source units and the supplied work allowance
(default 512). Unresolved dependencies and budget exhaustion remain visible.
See [VALIDATION_M112.md](VALIDATION_M112.md) for measured coverage.

---

# M111 — Independent utterances and contextual participants

In the opt-in situated profile, an explicit speech-matrix name can introduce a source-local identity without certifying its category. Independently owned later utterances retain their attributed scope. `source_activation.situated_identity.perspective_hypotheses` records a bounded, unasserted reciprocal-turn perspective hypothesis with its source dependency. See [VALIDATION_M111.md](VALIDATION_M111.md).

---

# M110 — Source-owned utterance composition

The situated profile preserves explicit prefix, interrupted and postposed attributions, unique named vocatives, and consecutive addressed turns. `source_activation.situated_identity.utterance_spans` exposes original token spans for quote chunks; the existing native scope tree retains perspective and open learning dependencies. Partial attributed content is not asserted as world state. See [VALIDATION_M110.md](VALIDATION_M110.md).

---

# M105 — Recursive native ownership and state-conditioned attention

The experimental `situated=True` profile composes bounded positive coordinated matrix operations with shared native source addresses and competing definite references. Prior-state observations can activate guarded native transitions as hypotheses, without asserting or learning them. Frozen graded comprehension 6/25; lexical adaptive learning 6/6; 92 unique integrity tests passed across split execution. See [VALIDATION_M105.md](VALIDATION_M105.md) for scope, paired receipts and limitations.

---

# M99 — Native role closure from activation

`inspect()['units'][i]['source_activation']['joint']`, when present, records native candidates, their shared controller, resolved role assignments, open roles, source references and deferred spans. A scope-open candidate is not ordinary consensus. `converse()` can retrieve a unique counted group’s source-conditioned matrix relation through an explicit definite reference. Strict `ask()` does not promote it to proof. See [VALIDATION_M99.md](VALIDATION_M99.md) for limitations.

---

# M98 — Contextual activation before proposition construction

With the continuous relational reader, `inspect()['units'][i]['source_activation']` exposes source-owned `mentions`, lexical `anchors`, `open_contracts`, `reference_hypotheses` and bounded `nominal_constraints`. Open contracts contain native role requirements and compatible candidate references; `asserted` is false. Candidate nouns from prior units are available to subsequent native composition even if their first source unit could not be decoded. The role inventory itself does not certify propositions or create events. Exact reference spans and prior source units remain inspectable. Historical WH queries over a narrated kind relation can now retrieve the native relation with the past wrapper. See [VALIDATION_M98.md](VALIDATION_M98.md) for the paired replay and explicit limitations.

---

# M97 — Source-addressed contextual continuity

A missing source unit no longer necessarily prevents a conditional conversational answer about an earlier referent. The `consensus.discourse_frontier` inspection field retains original source indices, antecedent alternatives and open-unit dependencies. Relative scores are conditional on retained paths, not calibrated probabilities; unseen antecedent weight is `None`. `ask()` (strict) does not promote these contextual hypotheses to proofs. `converse()` and ordinary native `ask_meaning()` can use the provisional fallback.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
with Engine(diagnostics=False) as e:
    r = ContinuousMeaning(e, relational_composition=True, incremental=True)
    r.append('A dog had a bone. Blark zorn. He went to a room.')
    print(r.converse('Did the dog go to a room?'))  # conditional reference hypothesis
    print(r.ask('Did the dog go to a room?'))  # unknown
    print(r.inspect()['consensus']['discourse_frontier'])
```

Earlier source-owned nominal evidence may also license a partial interpretation of later bare-noun possession without creating a learned category. Grounding and withdrawal use the existing acquisition lifecycle. See `VALIDATION_M97.md` for limits (including retained kind handles and no general instance identity).

---

# M94 — Source-owned local meanings

The continuous reader can preserve bare nominal possession, plural category hypotheses, known marked role patterns and possessive proper-name labels without closing every supplementary attachment. Source-local conceptual query addresses are read-only and never become lexical lessons. An exact consensus relation can answer a conceptual WH question provisionally when another source unit is open. This is not a verified inference or a new world assertion. The same source consensus feeds existing `learning_needs()` and `acquire()`; no new knowledge store is introduced.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning
with Engine(diagnostics=False) as e:
    r = ContinuousMeaning(e, relational_composition=True, incremental=True)
    r.append('Beavers live in waterways. Blark zorn.')
    print(r.converse('Where do beavers live?'))  # probable, not verified
    print(r.learning_needs())
```

See `VALIDATION_M94.md` for constraints and remaining failure modes.

---

# M92 — Revision-aware continuous learning

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine("knowledge.sqlite") as engine:
    reader = ContinuousMeaning(engine, relational_composition=True, incremental=True)
    reader.append("A device is gray and velty.")
    print(reader.learning_needs())
    reader.teach("velty means warm.")
    print(reader.converse("Is the device warm?"))
    reader.teach("velty means cold.", correct=True)
    print(reader.converse("Is the device cold?"))
```

`ContinuousMeaning(engine.w, ...)` retains the old isolated snapshot behavior.
The attached reader reuses the existing journal; `acquire(documents)` accepts a bounded list of approved `{id, text}` source documents, and `learning_needs()` identifies category/action/property gaps. Reviewed lexical definitions use `teach()`; optional `kind` disambiguates a property/action equivalence. Source-acquired action definitions retain their participant domain; manual correction cannot overwrite them. Rebase invalidates stale interpretations, preserving original reader text. Reader text remains session-local; knowledge persists.

The adaptive evaluation is primary; legacy parser-output benchmarks are retired from the active distribution. See `VALIDATION_M92.md`.

---

# M69 experimental continuous meaning interface

```python
from cemm_grounded import Engine, atom
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine(chronological=True, diagnostics=False) as e:
    ada = e.introduce('Ada', 'person')
    door = e.introduce('door', 'door')
    e.observe(atom('state', subject=door, dimension='locked', value=True))
    reader = ContinuousMeaning(e.w, vector_hints=True)
    prefix = reader.append('Ada unlockedd the door.')
    assert prefix['graph']['winner'] is None
    result = reader.append('Ada opened the door.')
    print(result['graph']['winner']['choices'])  # preferred hypothesis only
    print(result['units'])  # source-owned roots, alternatives and gaps
```

`inspect(observed_after=...)` can reassess the current prefix against independent observations. `native_world` and `hypothetical_worlds` are disposable interpretations, not the original journal. Never use a target question as an observed outcome. No automatic adoption or learning occurs. `source_complete` is conservative and is not a semantic correctness guarantee. See `VALIDATION_M69.md` for ablations and limitations.

## M70 opt-in contextual and incremental experiment

```python
reader = ContinuousMeaning(world, contextual=True, native_completion=True,
                           incremental=True, vector_hints=True)
reader.append('A vornel is a device.')
result = reader.append('It is used to measure air pressure.')
print(result['work'])
print(result['graph']['status'])
```

`contextual` introduces candidate bindings to previous source-owned mentions;
`native_completion` reuses the existing native composer for complete bounded
nonchronological islands; `incremental` snapshots the initial world and caches
stable units and graph frontiers. Defaults preserve M69 behavior. All are
research options, not source admission. The result still exposes separate native
and graph interpretations; never treat their union as a final answer. See
`VALIDATION_M70.md` for the diagnostic results and open defects.

## M71 opt-in agreement view

```python
reader = ContinuousMeaning(world, unified=True, incremental=True)
reader.append('A vornel is a device.')
result = reader.append('It measures temperature.')
consensus = result['consensus']
print(consensus['units'])
# Hypothetical source-relative proofs only; no journal commit.
working = consensus['working_world']
closed = consensus['closed_world']
```

Use the new agreement view rather than unioning legacy providers. The working view retains partial roots; closed agreement requires complete source ownership and closed antecedents. Neither establishes translation truth or durable learning. See `VALIDATION_M71.md` for scope, diagnostics and benchmark receipts.

## M72 opt-in progressive nominal grounding

```python
from cemm_grounded.continuous_meaning import ContinuousMeaning
reader = ContinuousMeaning(world, progressive=True, incremental=True)
first = reader.append('A vornel is a device that uses glim energy.')
# Working agreement preserves the use relationship; head dependency open.
second = reader.append('A glim energy is a kind of energy.')
print(second['consensus']['concept_dependencies'])
# Native subtype evidence now closes this nominal dependency.
```

The original graph candidates remain unchanged; the progressive agreement projection retains a pending operand, checks independent source taxonomy, and promotes it only with native support. Use the `consensus` views, not the legacy raw provider union. No permanent acquisition is performed. See `VALIDATION_M72.md` and `evaluation/continuous72_receipt.json`.

## M73 opt-in open operation frontier

```python
reader = ContinuousMeaning(world, operations=True, incremental=True)
reader.append('A vornel glems water.')
reader.append('If a vornel glems water, the water becomes hot.')
result = reader.append('A vornel is a device.')
print(result['consensus']['operation_dependencies'])
# Explicit source consequence, still only a partial hypothetical model.
reader.append('A merval is a vornel.')
result = reader.append('A merval glems water.')
print(result['consensus']['operation_dependencies'][-1]['rehearsal'])
```

An independently decoded, source-owned open action/conditional may participate in the graph as a nonlexical alternative. The operation view reuses the native conditional action-model validator, subtype proofs and isolated rehearsal. `operations` implies `progressive`. Unmodeled effects, lexical identity and actual occurrences remain unresolved. `operation_world` is a disposable candidate-model view, not a complete model-selection or admission API; use `operation_dependencies` to inspect withheld/competing evidence. See `VALIDATION_M73.md`.

## M74 opt-in scoped operation roles

```python
reader = ContinuousMeaning(world, scoped_operations=True, incremental=True)
first = reader.append('If a vornel glims a door, it becomes open.')
# Two local bindings; no rule is admitted.
print(first['consensus']['scoped_operation_dependencies'])
reader.append('A vornel is a person.')
result = reader.append('A vornel glims a door.')
print(result['consensus']['operation_dependencies'])
# The prior conditional is revalidated under independent type evidence.
result = reader.append('A vornel is not a person.')
# Reopens the binding and removes the hypothetical prediction.
```

`scoped_operations` implies `operations`. The source-local native decoder enumerates ambiguous local references; a participial property also retains a candidate existential action, with the agent unbound. Temporal/progressive scope is preserved and cannot create a transition rule. Expanded regular-inflection hypotheses may link source roles or support explicitly hypothetical rehearsal (`open_action_morphology=True` together with `open_action_variants=True` on the native simulator). They do not install aliases. The reference-resolution projection may validate a previously ambiguous explicit conditional only when independent native taxonomy eliminates every other candidate and the original source model validator agrees. Raw graph candidates are preserved; inspect `consensus` for the current model status. No journal or production defaults change. See `VALIDATION_M74.md` and `evaluation/continuous74_receipt.json`.

## M75 opt-in source-owned fragment recovery

```python
reader = ContinuousMeaning(world, fragments=True, incremental=True)
reader.append('Water is an inorganic compound with the chemical formula H2O.')
result = reader.append('It is a transparent, tasteless, odorless, and nearly colorless chemical substance.')
for dependency in result['consensus']['fragment_dependencies']:
    print(dependency['unit'], dependency['candidates'], dependency['anchors'])
```

`fragments` implies M74's `scoped_operations`. The `fragment_dependencies` inventory exposes incomplete, scoped candidate meanings, source spans, lexical action contracts and missing evidence. It is not an answer-selection or admission API. Only the conservatively recovered explicit nominal spine may participate in working consensus; its unparsed attachment remains deferred. Unknown head, coordinated modifier and rank-selection hypotheses are not agreed claims. See `VALIDATION_M75.md` and `evaluation/continuous75_receipt.json` for comparison and limitations.

## M76 opt-in native proof convergence

```python
reader = ContinuousMeaning(world, convergence=True, incremental=True)
reader.append('A merpel is a zolven or a torven.')
result = reader.append('A zolven is a machine. A torven is a tool.')
print(result['consensus']['semantic_convergence'])
# Native taxonomy supports a merpel as an artifact in either branch.
```

`convergence` implies `fragments`. Reference alternatives remain in the raw graph, and `semantic_convergence` explains late role constraints and positive type proofs common to all supported alternatives. `fragment_convergence` reports independently supported nominal dependencies without creating new lexical meanings. An exact positive classification fragment may use the native causal composer to retain an unresolved `because` subtree; the matrix is partial working agreement only. See `VALIDATION_M76.md`, `evaluation/fresh76_manifest.py` and `evaluation/continuous76_receipt.json`. This is a disposable descriptive projection, not permanent knowledge admission or a general prose decoder.

## M77 opt-in native operand composition

```python
reader = ContinuousMeaning(world, operand_composition=True, incremental=True)
result = reader.append('The TPH-2 sensor measures temperature, pressure and humidity.')
for unit in result['units']:
    print(unit.get('operand_evidence'))
print(result['consensus'])
```

`operand_composition` implies `convergence`. The experimental bridge retains exact mixed alphanumeric source labels as descriptive handles, not established types or instances. The native composer builds coordinated operands and the frame's explicit distributive property role permits individually supported measurement consequences. Unknown property relations keep opaque and relational alternatives; deferred spans prevent full closure. Missing coordinated attachment groups retain open competing scope. Existing direct positive collection roots are checked as well. No occurrence is asserted and no lexical or persistent knowledge is admitted. See `VALIDATION_M77.md` and `evaluation/continuous77_receipt.json`.

## M78 opt-in recursive scope composition

```python
reader = ContinuousMeaning(world, recursive_scope=True, incremental=True)
result = reader.append('Each device has a sensor that measures temperature.')
print(result['units'][0].get('scope_evidence'))
print(result['consensus'])
```

`recursive_scope` implies `operand_composition`. Explicit each/every domain binders, positive bodies and bounded existential relative descriptions are composed into existing native `forall`/`exists` expressions. Positive partial projection preserves binder domains and shared witnesses; a separate structural weakening check prevents naked scoped conclusions. Plural collective restrictions remain open. Nested ambiguous attachments cannot be marked complete just because an inherited candidate was decoded. These are source-relative, hypothetical descriptive projections, not authenticated universal truths. General quantification, temporal scope, context-restricted domains and persistent acquisition remain incomplete. See `VALIDATION_M78.md` and `evaluation/continuous78_receipt.json`.

### M79: native direction geometry (experimental)

Use `ContinuousMeaning(world, directional=True)` to enable M78 plus bounded directional matrix composition. See `cemm_grounded/native_directions.py`, `cemm_grounded/directional_frontier.py` and `VALIDATION_M79.md`. Native axis signs support physical motion, ordered property changes and source-relative spatial order. `AxisProjection` is an explicitly supplied native convention; it does not claim learned metaphor semantics. Unbound domain, reference-frame and stance dependencies remain open. Do not use the standalone native-reader diagnostic as the unified agreement result.

### M80 experimental spatial mode

`ContinuousMeaning(world, spatial=True)` enables native qualitative topology, scoped spatial descriptions, coordinated locative composition, progressive grounding, and explicit local ordered preferences. See `VALIDATION_M80.md`, `cemm_grounded/native_spatial.py` (`topology`, `AxisMap`, `project_change`, `preferred_change`, `relative_value`), `tests/test_continuous80.py` and `evaluation/continuous80.py`. `directional=True` still uses the M79 adapter. The spatial mode does not perform live writes or permanent acquisition. The query fact capacity is separately bounded at 2048 in `World.ask`.

### M81: source-induced local directional mappings (experimental)

Use `ContinuousMeaning(world, analogical=True, incremental=True)`. For example, append `In the chart, moving right means an increase. In the chart, moving left means a decrease.` followed by `In the chart, temperature goes right.` Inspect `result['consensus']['analogical_frontier']` for fitted signed maps, source units, scoped projections and hypotheses. A contrary later definition revokes the projection. Unframed or physically ambiguous interpretations remain hypotheses. `contextual_meaning` retains the convention label around the proposition, and does not imply an unscoped event. See `VALIDATION_M81.md` and `evaluation/continuous81.py` for exact limits and reproduction.

### M82: whole-source composition (experimental)

Use `ContinuousMeaning(world, source_composition=True, incremental=True)`. This implies the M81 reader but requires no analogical definitions to reuse earlier nominal mentions or compose ordinary descriptions. Inspect each unit's `source_review` and `fragment_evidence.rank_projection` for arbitration, provenance and remaining dependencies. Strict full-source descriptive composition can supersede incomplete lexical candidates. Contextual retries and rank membership are provisional, and no live knowledge is admitted. See `VALIDATION_M82.md` and `evaluation/continuous82.py` for the paired benchmark and limitations.

### M83: contextual category composition (experimental)

Use `ContinuousMeaning(world, contextual_composition=True, incremental=True)`. This implies M82. Inspect `context_composition` and `prevalence_projection` in each unit for source-owned category labels, bounded subtype-selection projections and unresolved restrictions. The projections contribute to working agreement only; they do not create permanent facts or lexical entries. See `VALIDATION_M83.md` and `evaluation/source83_final.json` for the final paired comparison and limitations.

### M84 (experimental)

`ContinuousMeaning(world, relational_composition=True)` enables M83 plus
source-owned native relational supplementation and provisional compound
inflection refinement. Both retain open dependencies and do not commit
knowledge. See `VALIDATION_M84.md` for scope, diagnostics and limitations.

## M85 — shared relational ownership and source-relative questions

The descriptive native composer now checks the typed frame's nested operand
contract before splitting a relative clause at the matrix. The discourse
reference collector retains the matrix subject of content-bearing relations
without exporting references from the content. These two fixes affect the
native composer/graph, not the seed. Partial native completion can reuse the
exact conceptual anchor already owned by a lexical graph candidate when the
native reader would invent a definite scene witness; a licensed nominal
refinement remains open. The experimental agreement view remains opt-in.

```python
with Engine(diagnostics=False) as e:
    reader = ContinuousMeaning(e.w, relational_composition=True, incremental=True)
    reader.append('A norvel consists of containers that contain water. It is gray.')
    answer = reader.ask('What is it made of?')
    print(answer['evidence_level'])  # closed_agreement (source-relative)
    print(answer['native_answer']['bindings'])  # native restricted operand
    print(reader.ask('Is it gray?')['status'])  # supported
    print(reader.ask('Is it blue?')['status'])  # unknown, not a guess
```

Questions are separate from the source episode, answered using its existing
native working and closed proof worlds. `it` is supported for a unique shared
conceptual antecedent across all complete candidate paths. Ambiguity and
continuity holes produce structured abstentions; other pronoun forms stay
open. A larger working answer is not marked closed merely because a subset
has a closed proof. No natural language realization, external truth proof,
permanent learning, or chronological dialogue is implied. See
`VALIDATION_M85.md` and `evaluation/relational85_receipts.json`.

## M86 — recursive nominal convergence

A fully source-owned native descriptive tree with only typed nominal holes
can now survive native-island completion even without a closed subtree.
`ConceptFrontier` follows native frame roles, description and member
contracts to resolve these leaves without lifting their enclosing scopes.
Independent taxonomy evidence licenses each identity; an open but
source-owned negative classification can block closure but cannot create
new evidence. The existing working/closed views are recomputed with the
incremental candidate prefix reused. No new seed or ontology is needed.

```python
with Engine(diagnostics=False) as e:
    reader = ContinuousMeaning(e.w, relational_composition=True, incremental=True)
    reader.append('A norvel consists of containers that use glim energy.')
    print(reader.ask('What is it made of?')['evidence_level'])  # partial_agreement
    reader.append('Glim energy is a kind of energy.')
    answer = reader.ask('What is a norvel made of?')
    print(answer['evidence_level'])  # closed_agreement
    print(answer['grounding_dependencies'])  # evidence_units [1]
    reader.append('Glim energy is not energy.')
    print(reader.ask('What is a norvel made of?')['evidence_level'])  # partial_agreement
```

`ask` exposes the consensus source units used by a native proof and associated
nominal convergence receipts. They explain interpretation dependencies; they
are not a new proof system or external verification. `concept_dependencies`
includes `blocking_units` when an open negative taxonomy prevents closure.
Only positive, contracted nominal paths are resolved. Unknown operations,
ambiguous attachment, arbitrary nested scope, persistent acquisition and
natural language realization remain open. See `VALIDATION_M86.md` and
`evaluation/recursive86_m86.json` for staged receipts.

## M87: graded interpretation for ordinary conversation

`ask(question)` retains the M86 agreement-based behaviour for compatibility.
`converse(question)` (equivalent to `ask(question, mode='conversational')`)
uses that same answer first, then consults the existing complete graph paths
when agreement cannot answer. `ask_meaning(native_term)` exposes the same
graded native interface without a language adapter; `mode='strict'` selects
agreement only.

The graded path reuses source-owned graph candidates, native forks, native
proofs, the existing independent convergence rejections, and spatial
composition. It adds a bounded recency prior to existing native fit scores.
Weights are normalized over retained paths, not empirically calibrated
probabilities. A probable answer requires at least 0.65 relative weight and a
0.20 lead over the next supported or unresolved outcome. Unknown paths retain
their mass. Question content never raises the source interpretation's weight.

A probable answer can have `evidence_level='conditional_hypothesis'` (native
proof within preferred hypothetical paths) or `interpreted_hypothesis` (exact
source-owned relational term with unresolved native grounding requirements).
`answer_status` is the conditional answer, not `native_answer.status`;
`native_answer` reports actual proof status. The outer answer never claims
verified source truth or commits anything. The latter readout only accepts a
ground native atomic query or its explicit negation, not arbitrary derived
facts, and does not traverse nonasserting scope or nested restriction bodies.
The existing agreement and closed views are unchanged.

Source coverage, search exhaustion, late independent type rejection, missing
references and proof conflicts can withhold a graded answer. A conversational
question does not append to the episode. Recency is provisional and can change
when new source arrives. This is not natural-language realization, general
probabilistic inference, learned confidence calibration or autonomous acquisition.

## M88: context-conditioned native interpretation

With relational composition enabled, a missing local candidate may be
constructed using the existing native decoder in each complete retained
preceding descriptive hypothesis. The candidate carries its exact preceding
path license; graph search rejects attempts to join it to a different path.
Identical candidates retain all their supporting paths. All viable prefixes
must be covered before continuation is admitted. A conditional candidate can
participate in working agreement but not closed agreement, independent
concept acquisition, or an unrelated detached island. No question enters
source generation. Existing `converse` and `ask_meaning` interfaces are reused.

```python
with Engine(diagnostics=False) as e:
    reader = ContinuousMeaning(e.w, relational_composition=True, incremental=True)
    reader.append('A device is gray. A container is blue. It is a vornel.')
    reader.append('A merval is vornel.')
    q = atom('isa', subject=Ref('merval','kind'), kind=Ref('vornel','kind'))
    print(reader.ask_meaning(q)['evidence_level'])  # partial_agreement
```

A bounded nominal fallback also separates coordinated properties from a
reduced stative relation. For example, `A norvel is a gray or blue container
made of metal and water.` retains a scoped color disjunction and an additive
composition collection. Unknown modifiers keep a competing open meaning;
missing typed grounding marks the relation span deferred. Two English surface
aliases (`is composed`, `are composed`) reuse the existing composition
operation; no new native primitive or core seed entry was added. This is not
a general recursive nominal grammar or autonomous morphology acquisition.

The conditional fallback is bounded by 64 prefix graph attempts, eight retained
paths and eight distinct output candidates. It recomputes the prefix when
needed, rather than adding an incremental dependency scheduler. Missing paths,
open scopes, chronological worlds and budget exhaustion withhold this fallback.
Later structural refinement may invalidate an exact path license and reopen
meaning; it is not a general posterior revision mechanism. No speed or
permanent acquisition claim. See `VALIDATION_M88.md`.

## M89: scoped genitive operands and partial descriptive answers

The opt-in relational-composition profile can retain a missing descriptive
matrix with a spatially grounded nominal head, coordinated genitive operand,
a single spatial restrictor, and a single relative. The declared matrix frame
and existing native constructors supply the meaning. Composition and partitive
readings remain distinct graph choices; an explicit open attachment remainder
prevents strict agreement. Unsupported spatial relations or operation senses
retain their original spans and structured role arguments, without acquiring
new types or asserting effects. `beneath` is an authored English surface alias
for the existing downward spatial order. No core seed changes are made.

WH questions over an entity-valued content role of a descriptive native frame
can read out a structurally matching, unresolved source operand. This is not a
native proof. When the highest-ranked full bindings differ, but every returned
binding is a `restricted` operand with the same explicit head and combined
weight exceeds the existing confidence thresholds, the graded interface returns
`status='partial_description'`, `shared_description`, `description_weight`,
and the full weighted alternatives in `interpretation`. The shared description
is not a complete query binding or an asserted simplified proposition. The
strict API remains unchanged. Example:

```python
with Engine(diagnostics=False) as e:
    reader = ContinuousMeaning(e.w, relational_composition=True, incremental=True)
    reader.append('An aquifer consists of layers of rocks and sand beneath the '
                  'Earth’s surface that hold water in the spaces between particles.')
    answer = reader.converse('What is an aquifer made of?')
    print(answer['status'])                 # partial_description
    print(answer['shared_description'])     # answer: Ref(layer, kind), encoded
```

This is a bounded source-owned fallback, not an arbitrary-depth nominal parser.
It only operates when other providers produced no group. It allows one
explicit genitive head, at most one spatial marker and one relative, and uses
64 nominal steps with depth at most six. Unknown attachment remainder is
represented rather than exhaustively parsed. The numerical weights are not
calibrated, and the original graph's strict and graded positive benchmark
metrics are not increased by counting `partial_description`. See
`VALIDATION_M89.md` for frozen historical replay and authored diagnostics.

### M90: shared native scoped descriptions

The source graph computes `consensus['shared_description_frontier']` before
any question is asked. In the bounded relational profile, competing complete
path descriptions are structurally intersected at their native role addresses;
unknown paths retain their relative mass. A scoped nominal head stays an
operand, not a global assertion. Equal unresolved fragments retain their
original owners and offsets. A full disjunction, negation, modal or quantified
term is opaque unless identical; there is no projection out of such scope.

`converse()` still reports `partial_description` for the shared WH binding.
`shared_description` remains a compatibility readout of the nominal head;
`shared_subgraph` contains the recursive term and `shared_meaning` the enclosing
proposition. The original alternatives remain accessible. A later native
`ask_meaning()` with an explicit scoped descriptor can select an already
shared relational subdescription, but receives `partial_description`, never an
invented positive proof. `ask()` and strict `ask_meaning()` are unchanged.

This is source-owned provisional understanding, not autonomous acquisition or
new source evidence. The projection is recomputed over the surviving paths;
no permanent or speculative source claims are admitted. It does not yet
improve candidate generation for subsequent declaratives, resolve arbitrary
open operations, or perform unrestricted graph matching.

## M91: source-owned active description convergence

With `relational_composition=True, incremental=True`, a unique prior shared
restricted nominal description can guide a subsequent definite-subject
positive stative relation. For example, after a description of an aquifer's
layers, `The layers contain water.` can extend those particular layers rather
than assert that all layers contain water. The continuation carries its parent
unit and compatible path signatures. Unknown attachment remains a candidate.
The shared frontier and WH readout merge compatible positive restrictions at
the same address, retain the old holes, and report `source_units` and optional
`open_dependency_support`. This support is a candidate correspondence, not
learned operation equivalence or proof of the full earlier clause.

Explicit opaque nominal owners can also retain known positive native
properties alongside unresolved property fragments when other composition
fails. Neither change admits new permanent knowledge or changes seed bindings.
The scope continuation is bounded to direct restricted operands and a unique
eligible prior description; arbitrary scope and reference resolution remain
open. The historical independent proof path is preserved. The conversational
and consensus graph improvement does not guarantee that the separate
standalone diagnostic decoder observes the same scope.

The new `evaluation/realistic91_manifest.json` corpus is frozen independently
of the M91 changes. `evaluation/realistic91.py OUTPUT.json` reads paragraphs
and runs ordinary-language questions against the resulting reader, including
pre-exposure controls. Use it alongside `evaluation/pragmatic91.py` (historical
native-probe replay), not as an interchangeable score. See VALIDATION_M91.md.


## M93: learning partial operation consequences

`ContinuousMeaning.acquire()` now invokes the existing source support learner
with participant topics and unresolved action hints from the reader. The
operation frontier consumes durable source-admitted models as well as local
ones. `learning_needs()` includes scoped `known_consequences` when an action
remains lexically unresolved but a conditional effect is available.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine("knowledge.sqlite", diagnostics=False) as e:
    s = ContinuousMeaning(e, relational_composition=True, incremental=True)
    s.append("A person daxes a container.")
    s.acquire([{"id": "lesson",
                "text": "If a person daxes a container, the container becomes open."}])
    dependencies = s.inspect()["consensus"]["operation_dependencies"]
    step = next(i for i, row in enumerate(e.records, 1)
                if row["active"] and row.get("kind") == "external_action_model")
    s.correct_explanation(step, {"id": "correction",
        "text": "If a person daxes a container, the container becomes closed."})
```

`correct_explanation` is an explicit review operation on a single durable
source record. The action identity and participant domain must remain the
same. Rejected replacements do not publish a journal entry. Consequences are
hypothetical; independent contradictions are not overwritten. The reader
regenerates its passage on knowledge revision, as in M92. See
`VALIDATION_M93.md` for measured scope and limitations.

### M95 — partially grounded intended property changes

Known increase/decrease operations can retain an explicit property-of operand with an unknown dimension in supported descriptive forms. Native `why`/`how` queries may read a source-owned link provisionally when proof is withheld. Intention remains scoped. `learning_needs()` now includes direct native relational role requirements. See `VALIDATION_M95.md` for bounds, frozen benchmark results and executable integrity tests.

### M96 — narrative continuity and temporal qualification

Positive historical descriptions retain discourse referents while their factual relationships remain past-scoped. Native place-selection facets support bounded unmarked destinations; unresolved adverb-like fragments remain open. Reviewed target category acquisition accepts bare-subject definitions when identity and native classification constraints are satisfied. See [VALIDATION_M96.md](VALIDATION_M96.md) for paired results, reproduction and limits.

### M100: continuous native attention

The graph path carries a sparse attention state across source units, including
weak source mentions/operation anchors from undecodable units. Independent
matrix roles and native predicate/controller coordinates strengthen this state.
Native-compatible choices compete using the accumulated state before question
readout; all retained paths remain available to verification. Inspect graph
`ranked`/`pending_hypotheses` rows for `native_score`, `attention_score` and
`attention`, and source charts for `prior_attention`. Attention coordinates are
native references or tagged native predicate/controller coordinates, never new
world facts. Incremental replay preserves this state; source-anchor evidence
is part of the cache prefix. See `VALIDATION_M100.md` for paired results and
limitations. This does not resolve missing candidate construction, establish
calibrated probability, or change the admission and durable learning rules.

### M101: contextual native hypotheses
When relational composition is enabled, source activation can preserve a bounded role domain and context can propose native frames for an independently retained unresolved action. Inspect `units[i]['source_activation']['operation_predictions']` for proposed frames, direct/spread activation, hypothetical native rehearsal and unsearched alternatives. `learning_needs()` may include `contextual_hypotheses`; these are suggestions for clarification, not lessons or asserted facts. Reviewed teaching/withdrawal uses the existing journal. A scope-open retained prefix remains a hypothesis. See `VALIDATION_M101.md` for paired observations and unchanged external answer score.

### M102: incomplete native role attention
The source activation chart now includes `role_frontier` (native terms, source spans, `bound`, `open_roles`, native requirements, scope tokens, deferred spans, bounded checks and exhaustion). These are unasserted hypotheses. Independent role addresses can strengthen existing context before complete clause interpretation, and role-owned unfamiliar nominals can be exposed as learning targets. `learning_needs()` records their activation sources. Modal scope is preserved; incomplete or ambiguous ownership is not promoted into world facts. See `VALIDATION_M102.md` for the frozen benchmark, paired observations, and the unresolved action-teaching query.

## M103: experimental situated identity profile

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine(diagnostics=False) as engine:
    reader = ContinuousMeaning(engine, situated=True, incremental=True)
    reader.append('A container is gray. A container is blue. It is warm.')
    print(reader.converse('Is the blue container warm?'))  # probable
    print(reader.ask('Is the blue container warm?'))       # unknown
    print(reader.converse('Is a container blue?'))          # supported
```

The profile introduces independently owned concrete matrix participants into a disposable native World and projects the existing native graph onto those addresses. Identity allocation is limited to unambiguous single-head physical noun phrases; existing kind classifications and complex scope are not rewritten. An indefinite source mention may introduce a new witness instead of reusing an existing instance. A definite description only resolves when supported by the native registry and its state evidence. Existential instance questions use the existing native binder; they do not select an arbitrary recent entity. Source instances and modeled actions are not journal entries or executed events.

A complete local role term with a strictly bounded, detached spatial nominal may enter the existing graph as a partial agreement. The attachment remains explicitly deferred. This is not a general recursive scope solution. Backward state evidence over an identical entity address can suggest a native operation whose declared literal effect matches the later observation; the original unknown action remains, the hypothesis is scope-open and nonlexical, and it is exposed through existing learning needs. Later evidence neither proves a causal link nor establishes the unknown word's definition.

The disposable registry and graph inputs are replayed following a durable knowledge change. Unchanged reads reuse the source cache; appends can reuse source units but may recompute the graph frontier. The profile is opt-in because group identity, multi-role same-kind descriptions, generic/specific disambiguation, temporal event histories, and broader composition remain incomplete. See `VALIDATION_M103.md` for reproducible commands and failures.

## M104: source-addressed instance composition

The opt-in `situated=True` profile now first attempts the existing native role frontier with source-owned addresses. In bounded single-matrix relations, the native registry allocates individual role participants before the ordinary candidate-search pathway; distinct source spans may introduce distinct entities of the same kind. Inspect `units[i]['source_activation']['situated_identity']['role_addresses']` and `status == 'precomposition_instances'`. An unresolved modifier can retain tentative participants via the native fragment lifecycle without licensing its event. An exact subsequent definite may resume the provisional address, retaining partial identity grounding. The native query bridge reads simple role selections directly, retaining historical scope instead of requiring an executed occurrence. See `VALIDATION_M104.md` for scope restrictions and final results. All other inputs continue through the existing providers; this is a bounded primary path, not general joint composition.

### M106: locally owned incomplete relationship networks

In the opt-in `situated=True` profile, a positive coordinated native role network can retain an incomplete operation and local spatial attachments while projecting independent sibling relationships. Missing participants remain native variables within unresolved fragments, not borrowed witnesses. An unfamiliar coordinated operation with a source-owned inherited controller and explicitly delimited object uses the existing open-action constructor and is visible to `learning_needs()`. Reviewed learning, correction and withdrawal repair the network through the existing journal. A new witness owned solely by an unresolved operation is provisional. See `VALIDATION_M106.md` and paired receipts for bounds and reproduction. The frozen external benchmark is unchanged.

## M107: collective source addresses

With `situated=True`, an explicitly counted positive existential can introduce a source-local collective. It stores a native `count` over the exact member-kind description without manufacturing individual members. The plural definite address is distinct from a singular individual; multiple groups are not merged. Conditional contextual joint meanings retain incomplete role terms and unresolved attachments. See `VALIDATION_M107.md` for scope and reproduction.

### M108: Source-owned named collective membership

The situated profile can retain complete explicit name enumerations for a counted collective. Independently named members are allocated in the existing speculative native World, linked by scoped `part_of` and `designation` relationships, and can activate their exact native entity references during subsequent role composition. A unique immediately preceding counted collective can also be enriched by a separate naming sentence. The group count is not confused with member identity; mismatched/ambiguous lists remain unresolved, and collective events are not automatically distributed. See `VALIDATION_M108.md` for actual paired traces and limitations.


### M109: native dialogue ownership

With `situated=True`, the existing native scoped decoder can contribute a whole reported or modal meaning for an already grounded, uniquely resolved matrix participant. The `say` frame has an optional typed recipient role. An explicitly addressed quotation binds I and you in the local perspective, preserves imperative, negative-request and interrogative scope, and does not assert quoted content. Inspect `units[i]['source_activation']['situated_identity']` for `status == 'native_scoped_situation'`, `native_scope` and the optional `recipient`. Unresolved action content remains a learning target; reviewed teaching and correction use the existing journal. See `VALIDATION_M109.md` for scope restrictions and actual evaluation.

### M117: recursive query operands

Situated English questions reuse the native nominal constructor for a recursively
composed indefinite operand. A source-owned instance domain remains quantified;
a grounded descriptive term remains a value in its owning role. WH possession
readout queries the narrated native `has` relation (with past qualification when
present), rather than requiring an executed event. For example, after reading
`A child had a cup of cold water.`, both `Did the child have a cup of cold water?`
and `What did the child have?` can obtain source-relative native proofs, including
the full `filled`/`state_restriction` tree in the latter answer. No actual object
or executed episode is created by the question.

The repair is bounded to situated direct indefinite operand projection and
narrated possession readout. It does not reify nested source descriptors into
individual identities, resolve definite nested nominal ambiguity, or project
compound-kind adjectives as event-relative state observations. See
`VALIDATION_M117.md` and `evaluation/remaining_identity117.py` for measured
failures, including the unsafe source-level category fallback when two distinct
cups have the same description. Do not treat an unqualified supported category
readout in that trace as evidence of a unique concrete cup.

### M118: descriptive bearer identity

In situated reading, supported positive and historical direct lexical
roots can bind concrete heads inside `filled` and `state_restriction` to
independent source-addressed identities. Their full recursive descriptions
remain in the original native roles. Source-visible modifier states are
projected with their original scope; definite descriptions and genitives
can resolve through earlier unambiguous native descriptions/ownership.
Identical descriptors do not merge the actual individuals. The existing
native proof view weakens positive possession of a concrete described
bearer to possession of that bearer, but not its contents. WH readout
prefers the fuller description over duplicate weaker answers of the same
witness. Indefinite questions quantify the actual bearer domain, including
local current modifier conditions for possession, rather than introduce an
individual. `describe` and source activation expose the source identities.

M118 is bounded: the binder requires an eligible single lexical root and
explicit nominal addresses; ambiguous or scoped roots are not generally
reified. The existing direct compound kind remains as a registry label;
dynamic definite adjective matching and quantified dispute reporting are
not complete. See `VALIDATION_M118.md` for exact regressions, retained
failure traces and external corpus results.

### Ordinary reading and observational hypotheses (M122)

`read_and_learn` explicitly approves additional ordinary documents as acquisition
material. It extends an existing reading collection, derives revisable associations
from native situation roots, and (by default) also runs the existing explicit
source acquisition. No definitions or conditional rules are required for the
observational branch.

```python
from cemm_grounded import Engine
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine('reading.sqlite', diagnostics=False) as engine:
    reader = ContinuousMeaning(engine, situated=True, incremental=True,
                               source_id='target')
    if not reader.text:
        reader.append('A box was closed. A teacher daxes the box.')
    learned = reader.read_and_learn([
        {'id': 'story-a', 'text': 'A box was closed. A child daxes the box. The box becomes open.'},
        {'id': 'story-b', 'text': 'A bottle was closed. A person daxes the bottle. The bottle becomes open.'},
    ], acquire_explicit=False)
    print(learned['ordinary_reading']['models'])
    print(reader.inspect()['consensus']['operation_dependencies'])
    # A predicted state is not a proved or observed state.
    print(reader.ask('Is the box open?'))
```

The observation evidence includes exact participant references, source spans,
retained native roots, starting and resulting states, and competing intervening
operations. Multiple candidate effects remain open; only a shared result across
those effects is projected as a conditional prediction. Uncertain category
information may guide hypothetical simulation but is not factual type evidence.

Call with `replace=True` to correct the complete collection, or call
`engine.drop_support_scope('ordinary-reading')` to withdraw it. Reopening
reconstructs the observational frontier from journaled source documents. Explicitly
admitted knowledge has its separate existing evidence-withdrawal lifecycle;
withdrawal of an ordinary-reading scope does not revoke explicit acquisition.
Ordinary `append` retains a passage without approving it for general acquisition.

Current limits: at most 64 approved reading documents and 256 units across such
collections, with at most 32 units per document; the extractor uses ordered local
contrasts or positive post-relations and at most two connected intervening
operations. It does not infer causal truth, irregular aliases, factual state, or
execution authorization. Factored reference domains and complex nested operands
are not yet observational transfer targets. See VALIDATION_M122.md and the
ordinary-reading replay receipts for the measured natural-prose limitations.

## M124: autonomous reference learning

Install an approved local catalogue (JSON rows or a read-only indexed SQLite
catalogue). The default ContinuousMeaning reader attached to such an Engine
runs a bounded reference cycle after append/replace, including failed native
constructions. Bare World readers and engines without a library are unchanged.
Use `reference_learning=False` on a reader to disable automatic learning; use
`reader.learn_references()` to explicitly resume a cycle. `read_and_learn`
retains its ordinary-reading induction and can additionally resolve target
reference needs. Question methods remain read-only.

```python
from cemm_grounded import Engine, ReferenceLibrary
from cemm_grounded.continuous_meaning import ContinuousMeaning

with Engine('knowledge.sqlite', reference_library='evaluation/reference124/catalogue.json', diagnostics=False) as engine:
    reader = ContinuousMeaning(engine, situated=True, incremental=True, source_id='example')
    report = reader.append('A child bought a cup.')
    print(report['reference_learning']['provider_assessments'])
    print(reader.converse('What did the child buy?'))
```

The included 44-record catalogue is an explicitly reviewed pilot, not a
production dictionary. No lookup occurs against the Internet. Use
`python -m cemm_grounded.reference_import --help` to build an indexed catalogue
from approved local Wiktextract JSONL, WN-LMF XML, VerbNet XML, or normalized JSON.
WordNet and VerbNet require version-specific reviewed alignment maps before
universal noun-type or partial interaction projections can be admitted. See
`VALIDATION_M124.md` for results, scope, commands, limitations, and attribution.
