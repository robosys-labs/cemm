# M47 — reference continuity over unresolved native meanings

## Release scope

Based on the supplied M46 archive; profile `grounded-episode/47` requires replay of older journals. Runtime Python 13,591 → 13,655 lines (+64, +0.47%). No seed changes, additional dependencies, network access, LLM calls, or parallel truth store. The original situation IDs, typed operands, binding-frontier receipts, proof projection, and journal reconstruction are reused.

## Root cause and corrections

1. `situations.designation_candidates` previously rejected any preceding source with a gap. A subsequent demonstrative designation was lost even when all finite alternatives shared the same native category. `open_situation` now licenses the immediate source-relative identity from an exact validated retained binding receipt, provided all alternatives are projectable atomic descriptions with a shared registered situation category. Questions, past occurrences, nested scope, nonprojectable alternatives, multiple gaps and uncertain categories do not gain an identity through this narrow route. `situation_source` recognizes the identity at the original reference frontier; historical audit therefore does not incorrectly depend on future evidence.
2. The existing `meaning_reference` dependency gate already prevented direct assertion proof for a disputed recovered source. `World.projected` now applies the same guard to every derived proof row, including the situation identity of the designation itself. The source designation is retained in existing claims/assertions as source-relative naming evidence; it is not independently supported until its referent converges. No new occurrence or state write is admitted by the naming. Proof provenance includes the original root and late discrimination evidence. Contradictions and source withdrawal block dependent proofs. This is not a universal scheduler or a new truth store. The guard indexes the existing trace markers per projection; it does not establish an end-to-end performance improvement.
3. `World.remember_discourse` no longer globally discards independently bound nonprovisional participants because an action or property is unresolved. Only understood subject/object roles of those open predicates are eligible; opaque unresolved predicate operands are not themselves used as antecedents. The `session` exception path retains discourse over a validated direct binding root without committing the discarded speculative world. Unresolved actors are not assigned an arbitrary focus. Existing reference ambiguity and compatibility checks remain active.
4. `Grounder.nominal_boundary` previously excluded possessive determiners from possible nominal spans in open-action syntax. It now recognizes the span using the existing nominal-boundary rules; the existing possession decoder still selects the actual owner/member and can reject ambiguity. No vocabulary or verb-specific rules were added. In particular an unknown verb is not a verified occurrence, even if the subsequent observation is supported.

## Matched authored diagnostic

`evaluation/open_continuity47.py` is the same evaluator for both releases. It tests native proof and negative controls, not whether an implementation marker exists. The support probes require `status == 'supported'` and independent `verify_support`, not just verification of a denial. The unresolved action means the overall answer is partial, as it should be.

| Case | M46 | M47 |
|---|---|---|
| Designation before discriminating actor evidence | unknown | independently verified after evidence |
| Designation after discriminating actor evidence | independently verified | independently verified |
| `I zorked the printer.` followed by `It is online.` | old offline state still supported | new online observation supported (partial) |
| `I zorked my printer.` followed by `It is online.` | old offline state still supported | new online observation supported (partial) |
| `I rebooted my printer.` followed by `It is online.` | old offline state still supported | new online observation supported (partial) |
| Total | 1/5 | 5/5 |

Each designation case begins with Alex and Sam classified as entities, Target as a door, then an ambiguous statement that the entity opens Target. Late evidence classifies Alex as a door and Sam as a person. Both early and late designation sequences use the identical original situation ID. The early naming is unsupported until that evidence exists. Each chat case begins with an offline printer and an offline computer associated with the customer. Neither release is credited for merely verifying the older offline state. M47 preserves the customer and printer in the immediate discourse, records the explicit later online observation, retains the unknown verb as unresolved, and leaves the computer offline. No event is fabricated. Five of five negative controls pass in each release. The focused tests additionally establish that indirect situation projection does not bypass dependency gating, that reopen and evidence withdrawal preserve the correct frontier, and that two owned printers still require clarification. These are purposively authored development diagnostics, not a blind external corpus.

## Validation

- Full M46 suite: 309/309 on initial M47 before final possessive adjustment. Complete M47 regression suite: 316/316 (121.171 seconds on this environment), after the final runtime changes. The seven new tests were rerun after tightening their assertions (7/7, 2.317 seconds); no runtime edits followed the release suite.
- Open continuity matched diagnostic: M46 1/5 → M47 5/5, five negative controls passed.
- Existing continuity diagnostic 9/9; situation integration 3/3; retained scope 7/7; direct native root retention 7/7 (one top-level source decode per case; five effect-free recovered roots and two nonasserting roots). Earlier goal/procedure progression still works; the three published procedure examples remain 0/3.
- Frozen general support evaluation: 30/57 verified obligations, 24/24 problematic turns detected, zero independently supported false-answer foils. Published support excerpts remain 0/9 verified obligations; all seven turns require clarification. The improvement is narrow and does not establish general external prose competence.
- Prior operand-local caching remains operational; no fresh role-evidence checks for unchanged/unrelated information in the existing recovery diagnostic. Timing results are environment- and concurrency-sensitive. No wall-clock speedup is claimed; general semantic dependency scheduling, whole-world fork/replay removal, and checkpoint persistence remain outstanding.

## Limits and next work

This release uses the current proof-first retained root profile, not arbitrary open proposition or relationship reference. The new reference path requires an immediately preceding, audited finite binding gap with one category shared across all projectable atomic alternatives. General nonasserting scopes, unknown predicates as situation identities, long-range unresolved proposition reference, concurrent gaps, and arbitrary subsequent native composition remain outside this extension. Unknown-action discourse recovery does not guarantee unknown-action decoding for complex surface syntax. Existing candidate and context heuristics still need evaluation on longer natural transcripts. The full document pathway still reconstructs source-local graphs; there is no general durable materialized native checkpoint or dependency-local semantic scheduler. No claim of solved broad support comprehension is justified. The next work should trace remaining external-support failures into existing native roles and constraints, prioritizing recoverable meaning loss over additional isolated construction features.

## Reproduce

From the unpacked M47 directory:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/open_continuity47.py /tmp/open47.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support47.json
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous47.json
PYTHONPATH=. python evaluation/situation_integration44.py /tmp/integration47.json
PYTHONPATH=. python evaluation/open_scope45.py /tmp/scope47.json
PYTHONPATH=. python evaluation/native_root46.py /tmp/root47.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures47.json
sha256sum -c evaluation/runtime47.sha256
```

For matched M46, run `open_continuity47.py` outside the M47 package root with M46 on `PYTHONPATH`. `M47.patch` contains the runtime, focused tests and evaluator changes relative to M46. Original M46 release documentation preserved under `evaluation/`.
