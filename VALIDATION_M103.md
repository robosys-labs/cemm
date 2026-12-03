# M103 — source-local native situation and identity

## Scope and decision

The M102 audit was the basis for these changes, especially the kind/instance collapse, lost complete role fragments, query representation mismatch and missing backward convergence. M103 is an opt-in experiment (`situated=True`), not a replacement of the serial decoder. It uses the native World registry, existing graph Choice representation, role constraints, proof engine and Engine learning journal; no separate truth store, seed additions or dependencies. The legacy profile stays the default. No external action is executed and no scene witness is persisted to the journal.

## Implemented

- Allocate distinct concrete physical entity instances in a disposable World from independently owned, unambiguous source heads. Reuse uniquely resolved definite references. Carry native addresses into graph choices and attention instead of collapsing all individuals into their kind. Preserve ambiguous pronoun paths. State-qualified definite questions consult existing native proofs; explicit indefinite instance queries use native existential binders.
- Project a complete agreed role frontier into a partial matrix candidate when the remaining source is a bounded independently delimited spatial nominal. Keep unresolved attachments deferred; do not admit modal, negative, attributed or unsearched scopes through this route.
- Generate a nonlexical scope-open candidate and learning hypothesis for an unresolved action when a later independently agreed state on the *same native entity* matches a declared literal effect. Retain unknown as a competitor. This is an abductive suggestion, not an acquired definition or proof of causality. Durable teaching overrides the speculation; withdrawal restores uncertainty.

## Measured outcomes

| Measurement | M102 legacy | M103 situated |
|---|---:|---:|
| Frozen graded answers | 6/25 | 6/25 |
| Frozen strict answers | 4/25 | 4/25 |
| Lexical graph source units | 13/40 | 13/40 |
| Appropriate abstentions | 10/10 | 10/10 |
| Four naturalistic audit passages | 0/4 | 0/4 |
| Original reader after one lexical lesson | 5/6 | 6/6 |
| Corrected lexical answer | 5/6 | 6/6 |
| Transfer and restart retention | 5/6 each | 6/6 each |
| Stale/foil/withdrawn lexical positives | 0 | 0 |
| Archived approved-source acquisitions | 2/2 | 2/2 |
| Operational explanation learning, correction, transfer, retention | 4/4 each | 4/4 each |
| Unsupported unconditional consequence answers | 0 | 0 |
| Active integrity tests | 76 | 81 passing (76 inherited default + 5 situated) |

The frozen corpus SHA-256 remains `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. The graded scorer still rejects the structurally appropriate beaver-purpose answer. The new mode does not improve that answer or the frozen score. No scoring logic or seed changed. The archived M102 metrics are compared against actual final M103 runs; paired situation diagnostics were additionally executed against both package versions.

### Paired controls

- Two containers: M102 has zero native instances and one kind-level path. M103 has two source-local instances and two paths. Relative graph weights: 81.9988% for the blue container as warm, 18.0012% for gray. These are uncalibrated weights among retained hypotheses. A question about blue warmth is probable, gray warmth unknown, and both colors are independently supported. Asking whether 'it' is warm returns probable, not closed.
- `A child opens a box under a table.`: M102 unknown; M103 partial agreement on opening. No location relationship is asserted. Both negative and modal controls remain unknown for the positive query.
- `A child is warm. A box is closed. The child daxes the box.`: after appending `The box is open.`, opening becomes a native nonlexical hypothesis with a source-addressed later observation; earlier closing expectation and unknown remain. The question whether the child opened the box remains unknown. Teaching `Daxes means closes.` makes the close question supported; withdrawal removes support. A different newly introduced box being open cannot supply that evidence.
- Earlier M102 lesson failure: teaching `Daxes means closes.` after `A child opens a box under a table. A child daxes a box.` repairs the existential question `Does a child close a box?` in M103. The definite question is now unknown because there are two distinct child/box pairs, rather than implicitly treating both as one pair.
- `A child carefully opens a box.` still fails. The four fresh prose probes (tank, clinic, workshop, story) remain unknown. No broad narrative or general prose breakthrough is claimed.

## Reproduce

From the M103 package root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic103_situated.json --situated
PYTHONPATH=. python evaluation/adaptive103.py evaluation
PYTHONPATH=. python evaluation/situation103.py evaluation/situation103_m103.json --situated
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_102 python evaluation/situation103.py evaluation/situation103_m102.json
```

Receipts: `evaluation/tests103_active.txt`, `evaluation/realistic103_situated.json`, `evaluation/adaptive103_situated.json`, `evaluation/explanation103_situated.json`, `evaluation/situation103_m102.json`, `evaluation/situation103_m103.json`. The fresh samples are frozen in `evaluation/fresh103_manifest.json` (from the prior M102 audit). Authored diagnostics and adaptive tasks are development controls, not independent blind generalization evaluations.

## Outstanding limitations

- Identity projection currently follows local native composition; fully pre-compositional instance activation, arbitrary group/instance identity, opaque individual introduction, same-kind multi-role ownership, generic/individual distinctions, and arbitrary reference resolution are not solved. Only independently owned single-head concrete nominal cases are introduced. Complex descriptions remain partly kind-based. The profile remains opt-in to avoid silently changing established generic semantics.
- Local matrix recovery is intentionally narrow. It is another bounded bridge into the current graph, not general recursive ownership convergence. Unknown modifiers, embedded events, narrative causality, quantity groups and arbitrary scope remain significant failures.
- Backward matching is a bounded hypothesis producer using existing declared literal effects. It does not generally resolve temporal state transitions, intervening causes, state-driven intentions or all earlier bindings. Contradictory time-unspecified state observations require explicit temporal treatment. No new causal/world knowledge was introduced, so missing native relations such as thirst reduction remain missing.
- Attention weights remain heuristic. Scene identity is source-local to a registry/replay, not a durable globally stable identity. Unchanged input reuses source units; appends may recompute graph paths and changes in learned knowledge can regenerate the entire passage. No speedup claimed.
- The legacy 76 tests ran under their existing configuration, plus five tests specifically cover the new profile. The entire legacy suite has not been converted to the new representation. General external comprehension remains 24%; this is a focused foundation/learning improvement, not a completed P0 architecture.
