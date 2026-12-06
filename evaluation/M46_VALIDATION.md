# M46 — direct finite native open-root composition

## Release scope

Based on the supplied M45 archive. Profile `grounded-episode/46` requires replay of older journals. Native terms, existing binding-frontier receipts, situation proof, chronology, clarification and journal reconstruction are reused. Runtime Python 13,529 → 13,591 lines (+62, +0.46%). No new seed entries, external LLM calls, network calls, independent truth store, or dependencies.

## Root cause and correction

M45's `grounding.resolve()` closed finite ambiguity inside an anchored clause, before its enclosing source structure was available. `concepts.retain_binding()` then tried to recover the complete structure by re-decoding the entire source separately for each surviving local binding. That loses a source with a second independent ambiguity and repeats decoder work even for one hole.

- `session.py`: normal English textual ingestion enables the direct open-root path and resolves live variables at the complete source boundary before any admission. Actual interrogative force, rather than punctuation alone, identifies direct question roots. Transient decoder state is removed before committing a successful world. Native-adapter and other specialized paths retain existing behavior.
- `grounding.py`: a finite ambiguous operand may remain a native `Var`, with its domain carried through recursive composition even when grammar scratch holes are cleared. The full root is resolved with the existing bounded substitution and native constraints. Parse-branch equivalence includes these retained domains. Budget exhaustion remains a gap, never a uniqueness proof. Local search still occurs; this is not a complete lazy constraint solver.
- `world.py` and `language.py`: distinct live variables receive distinct names; an unresolved matrix subject does not become a known focus. Its finite candidate participants remain available in the existing local discourse context. Question inversion preserves the selected branch's live domains, refusing unequal domains. This does not establish universal anaphoric coreference.
- `concepts.py`: a direct root is already the original open graph, so every concrete alternative is obtained by native substitution instead of language re-decoding. The existing per-alternative speculative admission check remains. Direct receipts require the exact substituted whole root (or exact question/past-occurrence wrapper), not merely containment within another root. No effect or assertion is admitted by retention. Legacy local-failure reconstruction remains for unsupported pathways. The direct profile retains at most 64 concrete alternatives, up to eight domains, with the existing bounded 512-work search per resolution. New witnesses, unsupported operand shapes and free query-result variables are not generally licensed for retrospective projection.

## Matched authored development diagnostic

`evaluation/native_root46.py`, identical on M45 and M46. Context: Alex and Sam are entities; Target is a door. Subsequent evidence: Alex is a door; Sam is a person. The following cases retain open source structure before the late evidence, then check native proof, nonasserting scope and negative controls. Counts are top-level `Grounder.decode()` invocations during ingestion of the target source, not internal recursive parser calls or end-to-end timing.

| Case | M45 complete root / decodes | M46 complete root / decodes | M46 result |
|---|---:|---:|---|
| Conditional | yes / 3 | yes / 1 | verified |
| Negation | yes / 3 | yes / 1 | verified |
| Question | yes / 3 | yes / 1 | retained, nonasserting |
| Past occurrence | yes / 3 | yes / 1 | retained, nonasserting |
| Shared actor across coordinated actions | yes / 3 | yes / 1 | verified; one variable |
| Independent actors in temporal composition | no / 2 | yes / 1 | verified; two variables, four alternatives |
| Anaphoric actor in temporal composition | no / 2 | yes / 1 | verified; two variables, four alternatives |
| Total | 5/7 / 19 | 7/7 / 7 | five verified, two nonasserting |

The direct-path acceptance predicate includes one top-level decode and the direct root marker: M45 0/7, M46 7/7 by that *implementation-specific* predicate. This is not a general comprehension baseline of zero. The fair semantic retention comparison is 5/7 versus 7/7; effect-free recovered roots 3 versus 5. All seven negative controls pass on M46. Comparable five prior-retained cases: 15 → 5 source decodes (66.7% fewer). All seven: 19 → 7, including two newly successful roots. No wall-time speedup established; local binding search, per-alternative admission forks, graph comparison and verification remain.

## Regression and limitations

- Prior 304-test suite passed twice, including after open discourse and question-domain changes (latest 117.985 s). After the final exact-root audit tightening, five new direct-root tests and all ten original scope tests passed. The full suite was not rerun after that final audit-only check. Separate receipts: `evaluation/test_results46_regression.txt`, `evaluation/test_results46_focused.txt`, `evaluation/test_results46_scope_recheck.txt`.
- Existing scope diagnostic 7/7, continuity 9/9, integration 3/3; frozen support 30/57, all 24 problematic turns detected, zero supported foil answers. Prior published procedures remain 0/3; authored goal progression still verified. No new blind external corpus.
- Multiple finite identity holes now compose in one root. This does not solve unresolved predicates/attachment/force in general, arbitrary unknown anaphora, absent referents, or long-range discourse. A complete root is stored as part of a source-relative retained receipt, not automatically asserted or available as an arbitrary operand across future sentences.
- Existing document-learning path still reconstructs source-local context from raw text and validates complete generic claims. No durable materialized open-document graph yet. General reverse-dependency scheduling, checkpoint persistence, and removal of full-world copying/replay remain outstanding. The 30/57 support score is an important unchanged limitation.

## Reproduce

From the unpacked M46 directory:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/native_root46.py /tmp/native46.json
PYTHONPATH=. python evaluation/open_scope45.py /tmp/scope46.json
PYTHONPATH=. python evaluation/continuous43.py /tmp/continuous46.json
PYTHONPATH=. python evaluation/situation_integration44.py /tmp/integration46.json
PYTHONPATH=. python evaluation/support_assessment36.py /tmp/support46.json
PYTHONPATH=. python evaluation/procedures40.py /tmp/procedures46.json
sha256sum -c evaluation/runtime46.sha256
```

For the M45 matched baseline run the same M46 native-root evaluator from outside both package directories with M45 on `PYTHONPATH`. `M46.patch` contains all runtime, focused-test and evaluator edits relative to M45. Previous reports preserved in `evaluation/MILESTONE45_README.md` and `evaluation/M45_VALIDATION.md`.
