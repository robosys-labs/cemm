# CEMM Grounded Milestone 33 — native interaction grounding and temporal acquisition

## Executed external prose comparison

The exact five exposed documentation sentences inherited from M32 were evaluated without per-document lessons or assumed model bindings. M32 mapped only five obligations. The new evaluator maps all ten on both implementations, and the original runtime was rerun with the identical probes. This is a development comparison; it is not a blind holdout. The new lexical and native seeds were developed in response to the exposed failures.

| Sentence | M32 (remapped) | M33 |
|---|---:|---:|
| Heat pump operation | 2/2 | 2/2 |
| Refrigeration classification | 2/2 | 2/2 |
| Ground-source equipment | 0/2 | 2/2 |
| Spacecraft battery charging | 0/2 | 2/2 |
| Hubble power control | 0/2 | 2/2 |
| Total | 4/10 | 10/10 |

Zero soundly supported foils on either version. M33 reports five grounded sources, no outstanding source gaps. Initial lexical availability rises from 48/65 to 61/65 (73.85% to 93.85%), nonfunction words from 24/41 to 37/41 (58.54% to 90.24%). Lexical availability is not the same as comprehension. All six previously failing obligations now have complete verified source support. The exact text, positive and foil queries, native receipts, gap reports and runtime/evaluator fingerprints are in `evaluation/documentation_m32_mapped33.json` and `evaluation/documentation_m33.json`.

### Architectural diagnosis

The old decoder could retain participants and portions of their descriptions but lacked the native contracts for exchange, electrical charging and management, and lacked necessary nominal head and modifier grounding. The new generic frames express participant types, roles and possible changes; they deliberately contain no deterministic numerical effects. Their English bindings are separate from native contracts. The electric charging sense licenses the local patient attachment for a battery in a spacecraft, without applying that attachment preference to unrelated frames. This is a bounded sense-specific semantic assumption, not universal PP disambiguation. Power is grounded in the resource sense used in the Hubble excerpt, not a physical power/energy equivalence. `inspection` now distinguishes historical resolved gaps from outstanding gaps using active native grounding, retaining the underlying records. No full benchmark sentences were inserted into runtime seeds.

## Temporal and mathematical learning

- The descriptive sentence “The volume of a container increases by 1 L every 2 seconds.” now yields a native, independently verified `rate_change(property, delta, duration)` relation. The unit/role contract checks dimensional consistency, positive interval and nonzero change. The exact arithmetic evaluates 4 L plus three intervals as 7 L after six seconds. The source relation remains distinct from hypothetical repetition, and fractional intervals are not inferred without a continuous-time model. Incorrect dimension, altered source query and withdrawn evidence fail verification or rehearsal.
- Direct open actions in chronological episodes retain typed duration rather than treating it as another participant. The observation learner tests rate models alongside existing candidate families. Two independent container-pair observations (2 L/0 L to 1 L/1 L in 2 s; 5 L/1 L to 3 L/3 L in 4 s) identify signed rates −0.5 L/s and +0.5 L/s within the declared family. Rehearsal of six seconds at 10 L/1 L yields 7 L/4 L. Both predictions use the same initial state and the existing atomic write validator. The total modeled volume is unchanged; no general conservation law is established. Negative volume is rejected with neither write applied. Missing duration is rejected; withdrawal invalidates eligibility. No actual event, reviewed action alias, state or causal fact is installed.
- Competing assignment, addition, proportional and rate models remain underdetermined when the observations are identical. The learner requests differing starting values or elapsed time; a third independent timed episode supplies discriminating evidence. This is model-family discrimination, not general guard induction, causal identification or autonomous experimental design. Missing/ambiguous paired evidence blocks readiness. An incompatible prediction is surfaced as a simulation gap, not automatically interpreted as a hidden cause.
- The prior source-local concept accumulation mechanism remains tested, including learning the label radiation from grounded heat energy and motion through space, without a lexical lesson. The inherited radiation sentence is a simplified teaching definition, not a comprehensive physics definition. No new autonomous reading or external-search agent is implemented.

## Executed validation and regression

- **196/196** unit/invariant tests passed (47.492 seconds elapsed in this run, with other benchmark processes overlapping). M32 had 192. Four new tests exercise descriptive rate source verification, dimension rejection, timed multi-participant induction and atomic simulation, and discriminating evidence. Two old unknown-word fixtures were refreshed with novel nouns/actions, because the original solar/spacecraft terms and actions became known. The original prose is tested directly by the remapped evaluator. `evaluation/test_results33.txt`.
- Prior observational transfer **16/16**, unchanged (four additive, four proportional, four assignment, four Boolean inversion); `evaluation/observation_transfer_m33.json`.
- Prior conditional-action transfer **12/12**, unchanged; `evaluation/action_transfer_m33.json`.
- Earlier radiation, source-local concept accumulation, replay, withdrawal and provenance invariants remain part of the passing suite. Other historical evaluation programs were not rerun.
- Runtime Python LOC: 11,381 -> 11,452 (+71, +0.62%); eight existing Python modules and two seeds changed, no new runtime module or dependency. No controlled performance comparison was performed.
- Journal profile 33 requires replay of earlier journals; no automatic migration is supplied.

## Remaining gaps and next priorities

1. Descriptive mathematics supports a bounded explicit change-per-interval form, not arbitrary prose equations, variable-dependent relationships, implicit rates or general continuous dynamics.
2. Time-dependent observational learning uses explicit duration and adjacent paired observations in a chronological episode. Source-backed association remains a hypothesis; causal direction, prerequisites, hidden conditions and cross-context applicability are not proved.
3. Model selection can discriminate candidate families via varied elapsed time and initial state, but does not learn arbitrary context-dependent switching conditions. Multi-participant effects are composed atomically within a single interaction, not yet chained across arbitrary learned interactions.
4. Clarification requests and simulation gaps are available to the existing learning interface. A general autonomous information-seeking loop driven by prediction discrepancies is still outstanding.
5. The three external sentences satisfy the defined obligations, not all possible questions about real heat pumps, batteries, or power control. Broader unrestricted multi-paragraph comprehension requires fresh blind validation with held-out meanings and paraphrases. The original small nucleus goal is not reached.

## Reproduction

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/documentation33.py evaluation/documentation_m33.json
PYTHONPATH=. python evaluation/observation_transfer32.py evaluation/observation_transfer_m33.json
PYTHONPATH=. python evaluation/action_transfer31.py evaluation/action_transfer_m33.json
(cd cemm_grounded && sha256sum -c ../evaluation/runtime33.sha256)
```

To reproduce the baseline, execute the identical `documentation33.py` script from outside the M33 root with `PYTHONPATH` pointing at the original M32 package root. The prior validation is retained at `evaluation/VALIDATION32.md`; `evaluation/changes33.patch` records the runtime, test, evaluator and README differences from the uploaded archive.
