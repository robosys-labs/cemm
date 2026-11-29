# CEMM Grounded Milestone 32 — observation-driven mathematical hypotheses

## Architectural finding and repair

M31 retained explicit conditional consequences and could rehearse their native state writes. Its older reviewed action schema learner derived fixed Boolean assignments from adjacent reports, and a separate action matcher compared observations with pre-existing native frame effects. Neither exposed a reusable, unreviewed mathematical model learned from repeated quantitative or varying Boolean observations. Additionally, `has a volume of 500 mL` did not reliably become a native quantity state, and a bare numeric unit after `has` could become a count of an object named after the unit.

M32 uses existing dimension declarations for explicit owned quantitative descriptions, retaining exact unit-aware values. Bare number/unit descriptions without an explicit bearer dimension remain unresolved rather than becoming counts. Both seeds remain unchanged.

`observation_roles` retains only direct unresolved action roots in an explicitly chronological episode, using existing registered participants. The retained source receipt is independently audited; it is not an actual event. `observation_samples` extracts adjacent explicit state contrasts, stopping at events, other claims, gaps or unrelated observations. The legacy reviewed schema projection and the new observational hypothesis projection share this extraction. The latter groups observations by exact native role categories, with no assumed homonym equivalence across other categories. Varying states are compared against a finite set of mathematical candidates: fixed assignment, Boolean inversion, additive delta, and scalar multiplication. Rehearsal requires uniquely fitting candidates in that family, consistent and complete paired observation blocks, and at least two observations with disjoint participants. Missing observations are reported; a model remains partial even when its observed changes fit uniquely. Conflicting snapshots are not silently discarded to justify a prediction.

`Engine.action_models(surface)` exposes the candidates, paired observations, scope and source receipts. The existing clarification queue offers a discriminating observation question when alternatives remain. Responses are ordinary source evidence, not a lexical lesson. `Engine.simulate_sequence(..., observed_model=id)` explicitly selects a current eligible model for one hypothetical unknown action. The original source is audited and the model is reconstructed from evidence; stale or ineligible IDs are rejected. All selected effects read the same initial state and use the existing exact arithmetic and atomic write validator. Incomplete actions invalidate unmodeled state; successful modeled predictions do not count as completed actions. No source mutation, actual occurrence, lexical binding or causal assertion is made.

## Executed demonstrations

* Two separate container pairs have different initial volumes. Each unknown interaction is associated with a decrease of 500 mL in the subject and increase of 500 mL in the object. The derived deltas predict 3.5 L and 1.5 L when the hypothetical initial values are 4 L and 1 L. The arithmetic conserves the modeled total. Zero available source volume rejects the writes atomically; missing initial quantities produce a question.
* Two identical initial/final examples are insufficient to distinguish a fixed assignment from a delta or proportional change. An additional episode with different starting volumes resolves the ambiguity through the ordinary clarification interface.
* Contrary observations, ambiguous state blocks, modalities, negations, future statements, intervening claims, replay, withdrawal and tampered action receipts are covered by nine new invariant tests.

## Executed validation

- Full suite: **192/192** passing; all 183 M31 tests retained, nine added. `evaluation/test_results32.txt`.
- Constructed transfer, fixed evaluation seed, previously unused labels and varied exact values: **16/16** M32 versus **0/16** M31. Each case requires correct model family, two independent hypothetical applications, source audit, unchanged source world, no actual event or lexical lesson, and removal of eligibility after evidence withdrawal. M31 lacked the new unreviewed mathematical model selection interface, so the comparison measures bounded new capability, not representation-independent comprehension or an ablation of the entire decoder. `evaluation/observation_transfer_m32.json`, `evaluation/observation_transfer_m31.json`.

| Constructed model family | M31 | M32 |
|---|---:|---:|
| Additive transfer | 0/4 | 4/4 |
| Proportional change | 0/4 | 4/4 |
| Fixed assignment | 0/4 | 4/4 |
| Boolean inversion | 0/4 | 4/4 |

Lexical availability, measured before every read, is 1024/1120 words (91.43%) and 576/672 nonfunction words (85.71%) in both versions. The action-bearing sentences alone have 64/96 available words (66.67%, all nonfunction). These are lexical availability counts, not verified contextual understanding. The test is constructed, not a natural-text holdout. Its explicit state descriptions provide far more information than a single ordinary sentence about an unfamiliar action.

Previous conditional-action transfer rerun: **12/12**, unchanged (`evaluation/action_transfer_m32.json`). Earlier standalone benchmarks have not all been rerun.

### Unchanged external documentation corpus

| Sentence topic | Initial lexical availability | Initial nonfunction availability | Complete verified obligations |
|---|---:|---:|---:|
| Heat pump operation | 90.91% | 87.50% | 2/2 |
| Refrigeration classification | 90.91% | 87.50% | 2/2 |
| Ground-source equipment | 76.47% | 60.00% | 0/2 |
| Battery charging | 66.67% | 33.33% | 0/2 |
| Hubble power control | 50.00% | 22.22% | 0/2 |

Overall **4/10** complete verified obligations, 5 mapped, 0 supported foils; two sources grounded and three partial. Initial lexical availability 48/65 (73.85%), nonfunction 24/41 (58.54%). No new unrestricted corpus was introduced. The charging, exchange and management descriptions still lack complete native interaction grounding. `evaluation/documentation_m32.json`. No broad comprehension improvement is claimed.

## Scope, efficiency and compatibility

Python runtime: 11,251 to 11,381 lines (+130, approximately 1.16%). Five existing modules changed; no added runtime modules, seeds or external dependencies. No controlled timing benchmark was performed. The runtime remains much larger than the original 2,000-line target. Journal profile 32 requires replay; no automatic migration.

Observational hypotheses are restricted to one direct unary or subject/object action with already registered participants, explicit adjacent state descriptions and exact role-category groups, with a bounded 64-action candidate pool and 16-step observation windows. No causal identification from correlation, autonomous experimental intervention, continuous-time dynamics, arbitrary expressions, general rates, inferred conservation laws, hidden variables, or permanent action semantics are established. Boolean inversion and simple exact quantitative relationships are candidates within a declared family, not unique explanations in the universe of possible laws. Multiple role categories, missing effect addresses, context-specific variants and unobserved prerequisites may still require questions. Execution stops at incomplete footprints. Explicit model selection is required for rehearsal; no observed model is installed as a native fact. The older known-frame observational matcher remains a separate ranking mechanism, not an independent state store. The archive includes the inherited tests, historical evaluation receipts and current comparisons.

## Reproduction

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/observation_transfer32.py evaluation/observation_transfer_m32.json
PYTHONPATH=. python evaluation/action_transfer31.py evaluation/action_transfer_m32.json
PYTHONPATH=. python evaluation/documentation28.py evaluation/documentation_m32.json
(cd cemm_grounded && sha256sum -c ../evaluation/runtime32.sha256)
```

Run the identical observation-transfer script against M31 by setting `PYTHONPATH` to the M31 package root, from outside the M32 root. `evaluation/changes32.patch` shows runtime and test changes against M31. The runtime fingerprint in each new receipt identifies the implementation used.
