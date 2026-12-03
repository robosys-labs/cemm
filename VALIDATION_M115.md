# M115 — source-local dependency recovery and native relational entailment

## Scope and results

Baseline: exact CEMM Grounded Milestone 114 archive, SHA-256
`8380df06eaaf1ed346f2a012bd6c358aef5f04688f6e96f1f830918a6d519178`.
Seven runtime/seed files changed. Existing native terms, World, source journal,
acquisition, graph competition and reasoner remain authoritative. No new
storage schema, external language model, lexicon dependency or independent
interpreter. One explicit semantic specialization and two adapter grammar
annotations were added; these are disclosed below.

| Diagnostic | M114 | M115 |
|---|---:|---:|
| Authored narrative status/readout checks | 28/34 | 31/34 |
| Narrative controls | 10/10 | 10/10 |
| M113 composition English positive checks | 25/29 | 26/29 |
| M113 composition native positive checks | 23/27 | 24/27 |
| M113 composition controls, each interface | 29/29 | 29/29 |
| M112 dependency positives | 17/17 | 17/17 |
| M112 dependency abstentions | 8/8 | 8/8 |
| M112 conflict | preserved | preserved |
| Frozen natural-prose automatic grade | 9/25 | 9/25 |
| Frozen natural-prose strict grade | 6/25 | 6/25 |
| Frozen natural-prose unsupported controls | 10/10 | 10/10 |
| Frozen units with a lexical native-graph candidate | 14/42 | 14/42 |

Authored diagnostics are not blind benchmarks. The narrative grader checks
status and presence of a returned binding, not its independent semantic
correctness. Prior documentation identified a frozen-grader defect: a correct
beaver purpose readout is rejected by a serialized-string check. Applying the
same manual correction to both checkpoints gives 10/25; no gain is attributed
to M115. The eight new tests are behavioral transfer/safety checks. No
production latency or unrestricted comprehension claim is made.

## Exact failure traces and repaired boundaries

### 1. Source-owned controller without a resolved action

`Ada took a box. She bought a bag. She went home.`

M114 retains `unresolved_action(surface='took', subject=Ada, object=box)` and
competing `bought` roots, followed by competing past `go` roots. The problem is
not solely a missing pronoun entry. `_direct_attention` excludes nonlexical
choices, and `_matrix_atoms` excludes unresolved predicates. Source addresses
thus lose their independent controller activation. Additionally `_ask_probable`
rejects all paths containing unresolved senses, even when the requested later
proposition is grounded.

M115 admits only explicit situated entity roles from retained open matrix
actions to direct attention. It does not activate a fictional frame. The
previous singleton controller supplies a bounded path-local preference for
personal-pronoun continuity. Dependent references do not acquire another
independent mention reward. Alternatives are retained; relative weights are
heuristic and uncalibrated. A regression run found that an opaque kind-level
`Blark zorn` clause could otherwise displace a real controller; restricting the
new preference to source-addressed entity roles restores the existing
conditional gap behavior.

A descriptive fork can now omit only the exact owned unresolved operations
while retaining the same candidate path and identity registry. Occurrences,
open governing scope, and other unsupported nonlexical candidates are not
licensed by this relaxation. Full-path effect-delta replay is intentionally
not used for these descriptive-only forks; native transition audit remains.
The probable answer includes `open_units`, `support_verified=false`, and
`committed=false`. No unknown operation or hypothetical occurrence is admitted.
`Did Ada go home?` becomes probable/supported; `Did Ada take a box?` and
`What did Ada buy?` remain unknown. New names and opaque action forms transfer
this behavior (`Nora frints... She daxes... She went to a room`). Competing
explicit controllers still cannot receive a strict certificate.

### 2. Independent role island plus unresolved attachment

`A child opened a box near a door. The box was warm.`

M114's nominal chart can treat `box near` as a candidate nominal. The final
spatial operand's unresolved ownership conflicts with the frame-role chart.
The singular source composition route checked the local spatial suffix but
did not propagate the attachment receipt to the common binder.

M115 adds `near` as an open locative boundary, not a metric or directional
predicate. The singular and coordinated paths now use the same binder and
retain the exact landmark span and provisional source address. The native
matrix action and subsequent warm state survive. An unresolved_fragment keeps
its source span, landmark and matrix content; ownership of the spatial modifier
is not asserted. `Where was the box?` still abstains: the source has not
established which participant/event owns the attachment or a grounded proximity
relationship. Fresh opaque landmark `zindle` remains addressable in a later
sentence. Negative or modal source clauses do not become positive openings.

### 3. Relation entailment rather than a synonym list

`A dog went to a room. The dog returned home.`

M114 only has the object-transfer sense of `return`. It cannot preserve the
native motion destination nor derive the more general motion relation. M115
introduces typed `return_to(subject: physical, destination: place)` and a
positive native `entails` role map to `go`. The same role mapping mechanism is
used by existing `frame_projections` and proof provenance, with bounded
transitive traversal, required roles, declared kind compatibility and distinct
role guards. Past and existing positive situation wrappers remain intact.
Negative or modal scopes are not flattened; the reverse entailment is absent.
No extra event is executed by a description or projection.

The language adapter selects explicitly marked destination valency or an
explicit bare locative (`home`), rather than treating every transitive patient
as a place. Returning an object retains its previous native meaning. A
regression probe caught an initial valency ambiguity on `returned a box`; the
final shared selector restores that answer without licensing motion. The
native entailment is a declared reusable semantic contract, **not** automatic
acquisition of entailments from prose. `return_to`, its surface bindings,
`bare_locative_surfaces` and `open_locative_attachments` are the only seed
additions. No missing corpus nouns or irregular verbs were added to the seed.

## Remaining exact failures in frozen natural prose

The manifest hash and all per-question automatic grades remain unchanged.
The frozen corpus contains 42 source units, of which only 14 have a lexical
native-graph candidate; 28 have no such candidate. This is not equivalent to
28 units having no partial meaning. But the unchanged distribution shows that
improving scores among already generated candidates cannot by itself solve
broad comprehension. Representative actual source trace gaps:

| Source / unit | Recorded gap(s) | Foundation implicated |
|---|---|---|
| Dog fable: `A DOG once had a nice piece of meat for his dinner.` | nominal_budget | recursive part/whole, possessive and purpose attachment |
| Dog fable: `As the water was still and clear, he stopped to take a look at it.` | unresolved_fragment:matrix:missing_reference:person; classification_descriptor_unresolved | subordinate state ownership, controller and purpose |
| Dog fable: `He went sadly home.` | missing_reference:person | earlier source identity failed to activate, despite a later motion frame |
| Rabbit: `Then old Mrs. Rabbit took a basket and her umbrella, and went through the wood to the baker's.` | sequence_without_episode | proper-name continuity, multiple roles and unresolved morphology under coordination |
| Rabbit: `She bought a loaf of brown bread and five currant buns.` | missing_reference:person | earlier controller and compound/quantity roles |
| Moon: `The mantle extends from the top of the partially molten layer to the bottom of the Moon's crust.` | unknown_action:extends; marked_argument_attachment | recursively scoped relational operands |
| Budget prose: `Obligations typically include things like a mortgage payment or rent, utilities, healthcare, and childcare.` | unknown_action:include; example_coordination_scope | generic example set and classification vs part inclusion |
| Budget prose: `Knowing what you spend on a monthly basis can help you prioritize ...` | nominal_budget | meaning-valued operands, modal capability and causal purpose |

The frozen dog story has 3/12 units with lexical native-graph candidates,
beavers 7/9, Moon 2/7, rabbit 2/6, budget 0/8. The frozen report preserves all
misses. Exact irregular morphology such as took/take and bought/buy still
requires a lesson or discriminating evidence. Extended narrative needs a
shared incremental constraint frontier capable of independently materializing
matrix and nested owned relations even when full paths have absent units. The
existing sparse discourse frontier exists, but some probable/scoped readouts
still demand a complete path inventory. M115 does not relax those guards
indiscriminately. Next work: recursively combine local source role islands,
open scope and partial nominal relations in the existing native graph;
propagate across sparse gaps with explicit unobserved antecedents; acquire
and revise role-level relation entailments via existing evidence, not
lexical similarity; then validate transfer without adding passage vocabulary.
The 32-unit source limit remains. No broad prose or production throughput
improvement is claimed.

## Reproduction and receipts

From the project root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/narrative114.py
PYTHONPATH=. python evaluation/composition113.py /tmp/composition115.json
PYTHONPATH=. python evaluation/dependency112.py /tmp/dependency115.json
PYTHONPATH=. python evaluation/realistic91.py /tmp/realistic115.json --situated
```

The `evaluation/narrative115_review.json`, `evaluation/narrative114_m115.log`,
`evaluation/composition115_regression.json`, `evaluation/dependency115_regression.json`,
`evaluation/realistic115_situated.json` and `evaluation/tests_m115.log` files
retain actual results, source gaps and native readout evidence. `M115.patch`
is relative to the exact delivered M114 archive.

Final active regression suite: **219/219 passed**, including the 211 prior
active tests and eight new transfer tests (115.652 seconds in the local run).
