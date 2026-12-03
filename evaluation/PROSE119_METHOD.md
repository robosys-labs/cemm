# M119 independent prose evaluation

## Frozen scope

`prose119_manifest.json` was frozen before executing the M118 baseline and before final M119 integration. Its SHA-256 is `990117117b127c5d49232c62f4da049244dbe7871e07cb6d90b9fd937186c416`. `prose119_manifest.sha256` records the same hash. The manifest contains twelve fresh authored passages with 56 main questions: 35 positive targets and 21 controls. One learning case also has an explicit pre-lesson control and three transfer questions, comprising two positive targets and one control.

The harness additionally reads all five cases from the unchanged `realistic91_manifest.json`: 25 positive targets and ten unsupported controls. That file's SHA-256 is `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. Original paragraphs, questions, expected answers, and the existing `realistic91.grade` function remain unchanged. The original before-reading query schedule is preserved.

The authored passages deliberately exercise development targets: object and predicate coordination, continuations after an unknown action, evidence-backed irregular forms, activity and selected-content operands, quotation, modality, conditionals, negation, implicit quantifier domains, and ambiguous lexical meaning. They are independent transfer diagnostics, not a blind or representative general-language benchmark. They must not be described as measuring general comprehension accuracy.

## Routes and measurements

For each question, `run_m119.py` records strict native agreement, conversational readout, and the original external evaluator's route. It also asks the actual native term constructed by the English decoder when one is available. The harness does not author a substitute native translation for undecoded questions. A constructed target can itself contain unresolved meaning; its existence must not be confused with fully grounded interpretation.

The authored binding check inspects the selected native answer value. Entity labels and declared kinds are read from the retained source registry for display; the underlying identity is preserved. The grader does not search the entire response for an expected word. A returned collection can therefore satisfy a collection question without being mistaken for separate proofs about each member.

Verified support, verified denial, probable answers, matching partial descriptions, ambiguous partial descriptions, and unknown answers are counted separately. A matching partial description on an unsupported control is treated as a positive readout risk even when the answer says it is conditional. It is not counted as a verified false proof. Unsupported controls whose questions remain undecoded are explicitly identified and provide weaker evidence about scope handling.

Each result records all source alternatives and activation information, full answers, query timing, source-unit graph coverage, preservation of original source text, invariance of alternatives under questioning, and unchanged durable entity/claim/event counts. Python and JSON runtime hashes are captured before and after each complete run so an integration edit during evaluation is visible. Runtime timing is observational; repeated query routes and shared-host load preclude a microbenchmark claim.

Graph coverage is structural retention, not comprehension correctness. The extra `units_with_lexical_flag_and_closed_scope` count reports those two runtime flags literally; it does not certify that every descendant, role, identity, or lexical meaning is resolved.

`compare_m119.py` refuses changed source/probe schedules or manifest hashes. It retains literal external grades and reports evidence-category and control changes separately. It does not revise the old grader to reward new answer forms.

## Interpretation and stopping criteria

A reusable improvement needs evidence at the dependency that failed: retaining the original clause meaning, using the same native representation in a question, selecting a source-backed answer, and preserving governing scope. A source graph increase alone is insufficient. A correctly typed native query that still misses after bypassing English remains a source/proof/readout problem rather than an isolated query-construction failure.

Controls should demonstrate parsed scope as well as absence of a positive answer. Anonymous existential source content must not manufacture a named witness, a class label must not substitute for an individual, and a plausible learned action must not become an observed event. Source correction, lesson replacement/withdrawal, replay, and existing invariants require separate runtime tests; this diagnostic harness does not replace them.

The old external set contains known grading/interpretation caveats. The beaver-purpose answer can contain the native increase-in-water-depth meaning while failing the old string grader. The dog story states that he went home; its return-home question requires an additional history/familiarity interpretation. Neither caveat authorizes a silent change to the frozen score.

Post-freeze structural interventions are in `interventions119.py`. Shortening, splitting, or removing a modifier can isolate a bottleneck, but those altered sentences are not equivalent corpus replacements and are excluded from transfer totals. Files bearing `_interim` describe an integration-stage runtime, not the final release result.

`audit_scope119.py` and `audit_readout119.py` are unchanged copies of the earlier experimental audit scripts. They recheck the twelve scoped-clause fixtures and seven previously unsafe or degraded readout fixtures. Their observations are reported separately from the fresh transfer set.

## Reproduction

Run from the M119 repository root, selecting the runtime through an absolute `PYTHONPATH`:

```bash
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_118 python3 evaluation/run_m119.py evaluation/prose119_m118.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python3 evaluation/run_m119.py evaluation/prose119_m119.json
python3 evaluation/compare_m119.py evaluation/prose119_m118.json evaluation/prose119_m119.json evaluation/prose119_comparison.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python3 evaluation/audit_scope119.py evaluation/scope_controls_m119.json
PYTHONPATH=/absolute/path/to/CEMM_Grounded_Milestone_119 python3 evaluation/audit_readout119.py evaluation/readout_risks_m119.json
```

`--group external`, `--group authored`, and `--only CASE_ID` support targeted diagnosis. Complete comparison runs must use the same case schedule. Expected labels and questions are never fed to runtime learning. Only the explicit lessons in the frozen learning case are applied.
