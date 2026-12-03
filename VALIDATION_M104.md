# M104 — source-addressed native composition and role retrieval

## Scope

M104 continues the M102 audit and M103 situated profile. The objective is to make independently identified participants available to native composition, not just rewrite a completed kind-level proposition. The legacy default stays unchanged. The situated profile remains opt-in. No new native seed, language seed, module or external dependency was introduced.

## Implementation

- `meaning_search.role_frontier` retains a grounded controller hypothesis when a single unresolved adverb-shaped fragment follows it. The fragment is not assumed to be manner or semantically harmless. The original role alternatives remain inspectable.
- `meaning_graph.compose_source_situation` consumes the already existing source-owned role terms before the serial candidate-generation pathway. For a bounded single matrix action with unambiguous source spans it creates the native World participants in a transaction, then constructs the native proposition with those addresses. Same-kind roles receive distinct addresses when introduced at distinct spans. This is not a second truth store. A recognized local spatial nominal attachment may remain deferred without making its location or material content factual.
- An unresolved modifier may change event scope. Reuse `World.keep_fragment` to make newly introduced identities provisional and remove their introduction type assertions. Preserve the scope-open relation and the source spans. A later independently addressed definite can reuse the uniquely identified provisional native reference, but the reference remains tentative and the new relation carries a dependency. Do not certify the earlier event or equate a subsequent independent indefinite introduction with it.
- The situated query bridge translates simple narrated native role-selection questions into native relation queries with explicit free role variables. Historical WH questions preserve the native `past` wrapper instead of requiring an executed occurrence. Explicit repeated indefinite participants of one kind receive separate existential variables when the occurrence count and the remaining native role count agree. No new fact is asserted and no chronology/event is executed.

## Final evaluation (actual executions)

| Measurement | M103 situated | M104 situated |
|---|---:|---:|
| Frozen graded answers | 6/25 | 6/25 |
| Frozen agreement-based answers | 4/25 | 5/25 |
| Source units with lexical graph candidate | 13/40 | 13/40 |
| Appropriate abstentions | 10/10 | 10/10 |
| Four naturalistic audit passages | 0/4 | 1/4 |
| Original reader after one lexical lesson | 6/6 | 6/6 |
| Lexical correction, transfer and restart retention | 6/6 each | 6/6 each |
| Archived approved-source acquisitions | 2/2 | 2/2 |
| Consequence learning, correction, transfer and retention | 4/4 each | 4/4 each |
| Stale/foil/withdrawn lexical positives | 0 | 0 |
| Stale/unsupported unconditional consequence positives | 0 | 0 |
| Active semantic-integrity tests | 81 | 86 passing |

Frozen manifest SHA-256: `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. No source or scoring change. The beaver-location query now receives agreement rather than a probable readout. The frozen graded scorer continues to reject the structurally appropriate beaver-purpose result; its exact score is reported unchanged. M104 does not fix the other external failures. The fresh audit passages are authored development cases, not held-out public-source evaluation.

### Paired controls

- `A child sees a child.`: M103 yields an unknown answer to the existential question; M104 constructs different subject and object instance addresses before the ordinary candidate search and answers supported. The existential query does not impose a general new rule of distinctness; the source has two separately introduced participants.
- `A child carefully opens a box. The child is warm.`: M103's warm answer is closed, on a later-introduced identity rather than the initial actor. M104 retains a tentative child and box in the first unit, resumes the exact child address in the second, and answers the warmth question with partial agreement. Both present and past questions about opening remain unknown. Unknown modifiers including `nearly` and `allegedly` do not license positive opening answers. These experiments do not acquire a definition of `carefully` or infer it is a manner modifier.
- `A child nearly opens a box. A child is warm. The child is cold.`: M103 supports the final ambiguous cold question; M104 remains unknown. The two possible child identities must not be silently merged or selected as certain.
- `A machine heats water in a metal container.`: M104 retains the heating relation with independently addressed machine and water; the metal-container attachment remains deferred. `What does the machine heat?` retrieves water through the native role query with partial agreement, whereas M103 returned unknown. The full three-sentence workshop passage from the earlier audit now answers the same question; the other three audit passages remain unknown.
- `A child carried a box to a room.`: M104 returns a native box identity for `What did the child carry?` and `room` for `Where did the child carry the box?` with closed agreement. The current-tense `What does the child carry?` stays unknown. No executed event is created. `room` remains a place kind rather than an independent room instance in this control.
- Modal, negative, conditional, unresolved-attribution and near-event controls remain unknown on positive action queries. All receipts include durable Engine entity/event counts.

All 81 inherited active tests passed in their existing configuration, plus five new integrity tests. The active suite ran in 39.226 seconds in the local concurrent evaluation environment; this is not a production benchmark or a claimed speedup. Net runtime changes: +153 lines (continuous_meaning +8, meaning_graph +136, meaning_search +9). Three existing runtime modules modified.

## Reproduce

Run from package root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic104_situated.json --situated
PYTHONPATH=. python evaluation/situation103.py evaluation/situation104_m104.json --situated
PYTHONPATH=. python evaluation/source_situation104.py evaluation/source_situation104_m104.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_103 python evaluation/source_situation104.py evaluation/source_situation104_m103.json
PYTHONPATH=. python evaluation/adaptive103.py /tmp/learning104
```

The unchanged adaptive script writes `adaptive103_situated.json` and `explanation103_situated.json` in its output folder; the M104 release preserves those receipts under M104 filenames. `evaluation/tests104_active.txt` contains final test output. The previously frozen realistic and fresh manifests remain available. All paired M104 controls were executed against both versions.

## Limitations and next architecture

The new primary path covers only unambiguous single-matrix native action contracts with explicit independently owned, grounded noun spans. Role terms themselves still begin as kind-level hypotheses; full instance activation before even role-domain construction, arbitrary compound descriptions, group identity, coordinated event networks, generic-versus-instance distinctions, and unknown-operation construction remain incomplete. In particular the `-ly` surface shape only generates an open controller hypothesis, not a learned adverb class or an assertion. More general modifier semantics require teachable native scope constraints.

The old serial pathway remains for unsupported inputs; this is not a complete replacement or an unrestricted general parser. Scope guards and supported attachment classes are bounded. Source-local tentative identity resumption currently requires a unique exact definite and does not implement independent temporal identity grounding. Unknown or ambiguous references do not automatically become established facts. State-driven semantic expectations, general recursive convergence, selective replay, and unrestricted natural-language realization remain outstanding. No performance improvement or general prose breakthrough is claimed.

The next priority is to use native event and nominal ownership recursively across clauses, with explicit alternative instance/group bindings, rather than adding another late-stage provider. Test later context as evidence that revises earlier role boundaries; learn modifier and causal scope from explanation and correction. Use the unchanged fresh and public-source tasks as observations and keep the adaptive learning tests as integrity measurements, not frozen candidate-score gates.
