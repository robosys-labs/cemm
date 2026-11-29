# CEMM Grounded Milestone 34 — fresh external-prose comparison and process convergence

## Scope and method

The goal is to test generalization, identify real limitations and improve native meaning composition, not optimize a single score. All documents are read in independent source sessions (sentences within a document share context). No per-document lexical lessons. A positive obligation counts only when the evaluator verifies complete source support and the negative foil is not soundly supported. Unmapped obligations count as failures. Seed-only facts do not pass. These are small purposively selected educational excerpts, not a statistically representative or randomized blind holdout. Source text, query/foil, read gaps, receipts, provenance, timings and hashes are included in evaluation JSONs. Timings are not controlled performance measurements.

## Stage A — new USGS prose, evaluator fixed before first M33 run

| Obligation | M33 | M34 |
|---|---:|---:|
| Gravity causes downward motion of water on land | 0 | 1 |
| Gravity retained as cause of the coordinated rain/snow/hail descent from clouds | 0 | 1 |
| Evaporation and condensation are opposites | 1 | 1 |
| Condensation is a process | 1 | 1 |
| Condensation defined by water vapor becoming liquid water | 1 | 1 |
| Condensation causes cloud formation | 0 | 1 |
| Total | 3/6 | 6/6 |

The five sentences were selected from USGS Water Cycle, Evaporation and Beginner Water Cycle, with exact URLs/text in `evaluation/fresh34.py`. `fresh34.sha256` fixes the evaluator. `fresh_m33.json` is the executed baseline; `fresh_m34_initial.json` records the first repair; `fresh_m34.json` records the final runtime. Both versions supported zero false-answer foils. Initial lexical availability 28/41 -> 33/41 (68.29% -> 80.49%), nonfunction vocabulary 14/27 -> 19/27 (51.85% -> 70.37%). All five sentences meet their selected obligations, but final source-grounding statuses are 3 grounded and 2 partial. Therefore this is not five completely understood sentences under arbitrary queries.

### Root causes and repairs

- `core_seed.json`: seven elementary kinds (force, gravity, precipitation, rain, snow, hail, land), native motion optional direction/origin/location and intransitive formation roles. Direction values are typed and enumerated; no numerical force law, no deterministic motion or formation effect. `grounding.py` validates declared constant roles, `world.py` recognizes sort constraints. Motion origin/location constraints remain bounded; the spatial role of objects such as clouds may still be incompletely grounded.
- `language_en.json` and `language.py`: distinct directional-motion and scalar-change senses, bounded role defaults, direction adverbials and explicit source/context roles. The unknown abstract nominal handle uses a lexical suffix heuristic for identity retention, not a semantic type assertion. No condensation, evaporation or full benchmark sentences are added to the seed. The source may support an opaque causal description without knowing the underlying mechanism.
- `composition.py`: validates controlled causal structures containing coordinated participants before splitting possible root coordination. This prevents a nominal coordination inside an embedded proposition from becoming independent clauses. Not a universal coordination parser.

## Stage B — additional NASA prose after the first runtime freeze

`evaluation/runtime34_initial.sha256` records the first runtime before these additional passages were selected. `postfreeze34.py` and `postfreeze34.sha256` record the chosen evaluation; `postfreeze_m34_initial.json` captures the frozen-runtime result; `postfreeze_m34.json` repeats the same evaluator after adding process rehearsal (no further decoder or seed tuning).

| Subject | Obligations | Mapped | Complete verified |
|---|---:|---:|---:|
| Gravity as an attractive force | 2 | 1 | 0 |
| Cloud formation with cooling and condensation | 1 | 1 | 0 |
| Warm vapor moving upward in Earth's atmosphere | 1 | 1 | 0 |
| Rising vapor and cooling atmosphere | 1 | 0 | 0 |
| Orbital period and semi-major axis proportionality | 1 | 0 | 0 |
| Total | 6 | 3 | 0 |

Zero supported foils (only mapped foils tested). Source grounding: 0 grounded, 3 partial, 2 unresolved. Initial lexical availability 74.19%, nonfunction availability 60%. There are evaluation deficiencies as well as nucleus deficiencies: the warm-vapor probe uses an incorrect Boolean `hot` representation rather than the thermal-level enum; the temporal cloud probe needs verification of its scoped condition representation. The force classification probe requires source-backed support, not the seed-only gravity taxonomy. Thus 0/6 is a conservative protocol score, not proof that every mapped interpretation is absent or false. Preserve these receipts; correct probe mappings transparently before the next comparison. Full algebraic property relationships, multi-participant attraction and correlated continuous changes still need native representational closure. Do not tune a single sentence.

## Stage C — reuse acquired definitions through native process rehearsal

`Engine.rehearse_process` projects explicit verified same-bearer physical phase transition definitions using the existing source graph, proof engine, type evidence and phase validation. It has no persistent model store and no special labels. It requires exact category/participant identity and known initial phase, and does not infer execution, applicability conditions, sufficient causes, rates or actual state. The result includes source trace and a noncommitted hypothetical final phase. Alternative definitions with the same initial phase and different outcomes block selection. Missing definition, initial state, incompatible starting phase, competing outcomes and mismatched observation create bounded structured information requests. No automatic external retrieval or committed model revision is implemented.

Three additional invariant tests in `tests/test_process_rehearsal34.py` passed:
1. Retain a source causal statement about unknown condensation, acquire its process definition in a later sentence, rehearse gas -> liquid, verify the source, preserve earlier causal evidence and avoid world writes. Historical and withdrawn definitions do not license execution.
2. The invented label `zelation` (not seeded) works under the same mechanism; predicted liquid vs observed solid generates a question with exact states. Unknown start, wrong phase, wrong participant and invalid enum do not produce a predicted effect. Journal reopen preserves the result.
3. Competing explicit definitions yield two models and no chosen output until distinguishing evidence exists.

This is a narrow instance of semantic-to-simulation convergence, not a general learned process compiler. The nonce example is a controlled transfer test, not a new published passage. The disagreement API accepts a supplied observation; its questions are not yet integrated into the autonomous reading/learning queue. Evidence requests are not automatically answered by a source crawler.

## Regression and cost

- **199/199** tests passed, including all 196 M33 tests and three new process-rehearsal tests. Final run 34.140 s with other evaluator processes overlapping; no controlled speed claim. `evaluation/test_results34.txt`.
- M33 documentation development corpus: **10/10**, zero supported foils; `evaluation/documentation_m34.json`.
- Prior observation transfer: **16/16**; `evaluation/observation_transfer_m34.json`.
- Prior conditional-action transfer: **12/12**; `evaluation/action_transfer_m34.json`.
- Final USGS development corpus **6/6**; NASA follow-up **0/6**, unchanged from initial frozen runtime. Zero supported mapped foils on both.
- Runtime Python LOC 11,452 -> 11,584 (+132, +1.15%); six existing Python modules and two seed files changed. No new runtime dependencies or modules. Existing runtime is already much larger than the aspirational small nucleus.
- Profile 34 requires replay of previous journals; no automatic migration.

## Priorities carried forward

1. P0: complete native recursive algebraic relationships over owned quantities, including powers and proportionality. Bind variable ownership and units, then map prose into existing native computation instead of specific equation phrases.
2. P0: learn continuously changing and temporally correlated state variables. Keep temporal coexistence distinct from causality and preserve scoped conditions and initial states.
3. P0: generalize process descriptions into typed state/effect contracts with multiple participants and conditions. Connect observation contrasts to discovered guards. Phase rehearsal is only a bounded example. Model selection across a single timed interaction is supported from M33, but general composed learned dynamics are not proved.
4. P1: integrate structured discrepancy questions into a shared resumable evidence-acquisition loop. Require source provenance, competing interpretations and confirmation or discrimination; do not invent a hidden cause.
5. Correct the NASA evaluator's mappings without altering historical receipts. Hold out new multi-paragraph texts from different domains; measure fully verified obligations, foil support, unresolved dependencies and reusable acquired knowledge, not vocabulary alone.

## Reproduction

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime34.sha256
sha256sum -c evaluation/fresh34.sha256
sha256sum -c evaluation/postfreeze34.sha256
PYTHONPATH=. python evaluation/fresh34.py /tmp/fresh_m34.json
PYTHONPATH=. python evaluation/postfreeze34.py /tmp/postfreeze_m34.json
PYTHONPATH=. python evaluation/documentation33.py /tmp/documentation_m34.json
PYTHONPATH=. python evaluation/observation_transfer32.py /tmp/observation_transfer_m34.json
PYTHONPATH=. python evaluation/action_transfer31.py /tmp/action_transfer_m34.json
```

The M33 baseline uses the same `fresh34.py` evaluator and the original M33 runtime. Historical evaluator and runtime hashes are supplied for reproducibility. `evaluation/VALIDATION33.md` preserves the previous report.
