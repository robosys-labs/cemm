# M45 — continuous native scope retention and dependency-local convergence

## Release scope

Based on the actual M44 release. Profile `grounded-episode/45` requires replay of older journals. Existing `Atom`, `Form`, `Ref`, `Var`, World, retained source receipts, situation projections, proof, event/state and journal machinery are reused. No new seed entries, external LLM calls, network calls, runtime dependencies or independent asserted knowledge store. Python runtime: 13,383 → 13,529 lines (+146, +1.09%).

- Matched scope diagnostic: M44 **0/7**, M45 **7/7**. Three independently verified whole-root proofs; four deliberately nonasserting roots retained; seven negative controls passed. `evaluation/open_scope_m44.json`, `evaluation/open_scope_m45.json`.
- Continuity diagnostic: **9/9**. Integration diagnostic: **3/3**. `evaluation/continuous_m45.json`, `evaluation/integration_m45.json`.
- Frozen support diagnostic: **30/57** verified obligations, 24/24 turns with unmet obligations have clarifications; zero supported test foils. 54 turns in 42 cases. `evaluation/support_assessment_m45.json`.
- Previously published procedures: **0/3** fully acquired; all three have no unsupported situated effects. `evaluation/procedures_m45.json`.
- Full suite: **304/304 passed** (294 existing + 10 new; 110.199 seconds). Ten new focused tests; results in `evaluation/test_results45_release.txt`.

These are development diagnostics. Scope retention is not the same as establishing truth, identifying an actual occurrence, satisfying an inquiry or understanding unrestricted text. No new blind external corpus was tested.

## Root cause and implemented correction

M44's finite binding receipt could contain only the inner native action at which reference selection failed. If the source described a condition, negation or temporal link, a recovered inner action was not a sound replacement for the whole source. Rejecting that projection was correct; discarding the enclosing structure was not.

`concepts.py`: retain the complete source root for every finite binding alternative (at most eight). Decode in the original speculative context with the alternative supplied, preserving outer native operators and references. Check that the root contains the exact original instantiated local graph; reject novel entities/witnesses, quantified/unsupported operands or incomplete alternatives. The immutable source receipt hashes the complete retained payload. A separate speculative admission check establishes whether a root can safely enter a retrospective effect-free source projection. An original query is wrapped as a question and past occurrence as qualified content; chronological/attributed inputs, unresolved modality, actual occurrences and state-writing roots are not automatically asserted. No new state or event history is written by retention. If the full root cannot be reconstructed within the supported bounded profile, the original gap remains.

`converged_bindings` narrows roots only when positive evidence grounds the survivor and explicit disjointness evidence arising later excludes all alternatives. It revalidates the native role/shape constraints and attaches original and resolving source dependencies. `recovered_bindings` exposes only licensed, nonoccurring, effect-free roots to proof. Composite planning preserves native scope. `situations.py` supplies stable original situation identity, with designation constrained to supported atomic interactions. Verification independently checks retained receipt shape, source, provenance, original target and content hash; replay rebuilds the graph. No ambiguous fact or hypothetical action is promoted merely by binding resolution.

`session.py` and `clarification.py`: a narrowed nonprojectable root can inform the next clarification, including its binding and dependency evidence (`converged_root`, `asserted: false`). This is not an assertion. In the focused chronological past-action case, confirmation through the existing `clarify` API produces one audited occurrence on replay. In the modal case, confirmation of the participant leaves a separate modality question. Later source withdrawal is tested for recovered scope; contradictory type evidence removes present support while earlier historical proof remains available. The new path also accepts ordinary revised text-source records.

### Matched diagnostic

Initial context: `Alex is an entity. Sam is an entity. Target is a door.` Later evidence: `Alex is a door. Sam is a person.` Neither candidate is initially sufficiently distinguished. The following authored sources are tested using the same gold and controls on both releases:

| Scope | M44 | M45 |
|---|---|---|
| `If the entity opens the Target, the Target is open.` | fail | whole conditional verified, neither consequent nor antecedent independently asserted |
| `The entity does not open the Target.` | fail | whole negation verified, positive action denied |
| `The entity opens the Target before Sam opens the Target.` | fail | temporal root verified, subordinate description stays nonoccurring |
| `The entity can open the Target.` | fail | full unresolved modality retained, not asserted |
| `Does the entity open the Target?` | fail | full question retained, not asserted |
| `The entity opened the Target.` | fail | past occurrence root retained, not asserted |
| `The entity opens the Target because the Target is closed.` | fail | full causal root retained, no retroactive state effect |

The last four pass the retention and negative-control obligation, not the proof-of-truth obligation. The chronological event and modal clarification tests separately verify the narrowed candidate and explicit confirmation behavior.

## P1: reverse type dependency invalidation

An append-only derived index locates retained binding frontiers without rescanning unrelated gap prefixes on each pass. It is not an independent knowledge store; audit still checks retained source receipts independently. Exact positive and signed taxonomy adjacency is compared against the previous derived graph. Reverse descendants over both old and current graphs identify affected operands and expected kinds. Changes to introduction/provenance and disjointness constraints remain invalidating. Unchanged operands skip rebuilding ancestry paths and signatures; affected ones use M44's exact path/evidence check. The cache is derived, not journaled; speculative forks share immutable snapshots, and publication replaces rather than mutates them. Snapshots publish after the recovery iterator is exhausted.

Matched instrumented `World.type_paths` calls within the recovery projection (one fixed frontier):

| Input change | M44 calls | M45 calls | M45 fresh role evidence checks |
|---|---:|---:|---:|
| Cold | 11 | 11 | 3 |
| Unchanged before resolution | 5 | 0 | 0 |
| Two relevant classifications | 15 | 13 | 2 |
| Unchanged after resolution | 11 | 6 | 0 |
| Unrelated classifications | 11 | 6 | 0 |
| Relevant contradiction | 7 | 4 | 1 |
| Unchanged after contradiction | 5 | 0 | 0 |

The final native shape and proof checks still run. Type graph construction/comparison and retained-frontier validation still occur. This is a reduction in counted work in a bounded native type-evidence path, **not a demonstrated end-to-end latency improvement or general reverse-dependency implementation**. Prior integration evaluator timings are preserved as local diagnostics, not a matched wall-clock speed claim.

## Reproduction

From the unpacked M45 directory:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/open_scope45.py /tmp/open_scope45.json
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous45.json
PYTHONPATH=. python evaluation/situation_integration44.py /tmp/integration45.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support45.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures45.json
sha256sum -c evaluation/runtime45.sha256
```

To rerun the matched M44 baseline, run the exact M45 scope evaluator from outside either package with the unpacked M44 package directory on `PYTHONPATH`. `M45.patch` contains runtime, focused tests and new evaluator changes relative to M44. Previous M44 docs preserved in `evaluation/MILESTONE44_README.md` and `evaluation/M44_VALIDATION.md`.

## Remaining P0/P1

- P0: complete root retention now works for supported finite entity-binding ambiguity. It still re-decodes the source per alternative at the initial retention boundary; a native decoder that returns incomplete whole roots directly would remove that workaround. Multiple simultaneous unresolved relationship/attachment/force holes and new witnesses are not generally covered. Nonprojectable roots are available to clarification but not universally integrated into arbitrary subsequent language composition. General long-range anaphora remains incomplete.
- P0: M44 persistent source scopes retain approved raw documents rather than durable materialized open native graphs. Source-local native graph continuity across separate acquisition calls is still partial. Do not treat retained source data as asserted knowledge.
- P1: reverse invalidation is limited to type evidence and finite binding frontiers. It does not yet schedule all dependent propositions, source-local pending roots, causal predictions and state/event corrections through a general reverse dependency graph. Whole-world copy and journal replay remain; validated persisted semantic checkpoints are outstanding.
- Next: make the existing decoder return an open native root and explicit holes as its primary result (including attachment and scope); keep it in the existing retained-source lifecycle. Then validate source-local native convergence and incremental reverse dependencies against cold reconstruction. Use multi-turn published transcripts as an acceptance benchmark rather than treating more isolated constructions as closure.

The unchanged 30/57 support score is an important boundary: these integration changes have not established general external prose comprehension. No production accuracy claim is supported.
