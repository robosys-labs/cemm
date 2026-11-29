# CEMM Grounded Milestone 31 — consequence learning before lexical closure

## Defect and architectural correction

M30 can retain an open action and separately execute known native effects, but it cannot reuse a conditional effect explicitly described for an unfamiliar action. A local definite reference can also become a fabricated instance or be rejected as a scoped witness; pronouns can select the wrong category by recency. M31 retains authenticated conditional descriptions of an open action, attaches explicitly resolved local participants to the consequence, and progressively grounds the action's roles when subsequent source classifications become available. No English lexical binding is installed. The role-bound model is a projection of retained source evidence, not a second knowledge store.

`concepts.action_rules` exposes direct conditional state descriptions after checking source receipts, grounded participant types, declared constraints and exact state values. `Engine.action_models(surface)` provides the accumulated outcomes, type/source evidence and candidate native literal effect contracts. Matching effects do not establish equivalence: for example, a door becoming open resembles the native `open` frame, which requires an unlocked door. That guard is only a candidate prerequisite until the unfamiliar action's complete model is known. Multiple compatible descriptions are combined only for an explicitly hypothetical occurrence under a shared-sense assumption. Contradictory results are disputed.

`simulate_sequence` uses the existing signed proof engine for the assumed open-action trigger, then the native validated-write path for explicit state acquisition. Ordinary logical conclusions remain separate from physical writes. A modeled result can be compatible while the overall step is underdetermined; the engine does not count it as a completed transition. Unmodeled state is conservatively invalidated in the scenario, and the sequence stops. The original world and journal are unchanged. The conditional proof is a verified proof under the explicit hypothetical application and supplied source descriptions, not independent certification of the scientific truth of the source or full lexical understanding. The existing clarification queue can now request further descriptions of prerequisites or consequences and ingest that evidence through `read` rather than requiring a lexical alias.

## Development demonstrations

1. `If a narl zorks a velt, the velt becomes cold.` initially retains the relation and local bearer but has no usable model. `A narl is a device. A velt is a container.` grounds its roles. An explicitly assumed action on two hypothetical instances predicts the cold state of the correct participant, with original and subsequent sources in the receipt. Withdrawal of the supporting classification or description invalidates the model.
2. `A person zorks a door. If a person zorks a door, the door becomes open.` exposes the native `open` contract as a possible effect match, including its declared locked-state prerequisite. No alias or actual event is admitted. A clarification supplying `If a person zorks a door, the door becomes unlocked.` augments the action model with another source-backed effect.
3. `If a person zorks a device, the device is online.` yields a conditional logical conclusion, not a physical state assignment.
4. Opposite results, ambiguous local pronouns, another indefinite noun, unsupported modal/temporal scopes, wrong role categories, stale sources and altered retained meanings are tested. No partial model grants permission to execute the unknown remainder.

## Executed validation

- Final regression suite: **183/183**, including all 172 original M30 tests and 11 new invariants. Existing tests were not removed or modified. `evaluation/test_results31.txt`.
- Constructed post-freeze transfer: **12/12** M31, **0/12** M30; four late-type-grounding sessions, four actor-outcome sessions, four logical-consequence sessions. Each successful case uses new labels, two distinct hypothetical participant assignments, verified conditional proofs, rejected reversed roles, no actual instances/events/lessons, no lexical binding, and source withdrawal. M30 lacks the action-model interface and open-action rehearsal; the comparison measures bounded capability, not representation-independent external comprehension. `evaluation/action_transfer_m31.json`, `evaluation/action_transfer_m30.json`.
- Initial sentence coverage across these constructed cases: **76/100 available words (76.00%)**; **32/56 nonfunction words (57.14%)**. Across all sentences, measured before each read: **144/180 words (80.00%)** and **60/96 nonfunction words (62.50%)**. Available lexical bindings are not certified contextual understanding.
- Final previous participant-description transfer rerun: **12/12**, same score as M30. `evaluation/participant_transfer_m31.json`. Older standalone experiments were not all rerun.
- Same unchanged exposed DOE/NASA documentation corpus: **4/10 complete source-backed obligations**, 5 mapped obligations, 0 supported foils. No improvement over M30. Two sources are grounded and three partial. Initial coverage across five sentences: **48/65 words (73.85%)** and **24/41 nonfunction words (58.54%)**. `evaluation/documentation_m31.json`.

| External sentence topic | Initial lexical availability | Initial nonfunction availability | Complete obligations |
|---|---:|---:|---:|
| Heat pump operation | 90.91% | 87.50% | 2/2 |
| Refrigeration classification | 90.91% | 87.50% | 2/2 |
| Ground-source equipment | 76.47% | 60.00% | 0/2 |
| Battery charging | 66.67% | 33.33% | 0/2 |
| Hubble power control | 50.00% | 22.22% | 0/2 |

No new unrestricted corpus was introduced. The NASA charging sentence still lacks a complete charging model: direct conditional acquisition is not enough to reconstruct energy storage from its ordinary descriptive wording. Five unmapped external obligations count as failures. The current evidence does not establish reliable unrestricted comprehension, arbitrary physical-law induction, learned mathematical rates or general temporal simulation.

## Footprint and compatibility

Python runtime 11,017 → 11,251 lines (+234, 2.12%); unchanged native and English seeds, no new runtime modules or external dependencies. The runtime remains Python, not a 2,000-line nucleus. Journal profile 31 requires replay; no automatic migration. No controlled timing comparison was performed. Scope is deliberately limited to exact surface/action-role signatures, unary or subject/object conceptual participants of distinct categories, a single explicitly bound state conclusion or native result assignment per positive direct conditional. The action model remains incomplete and same-form uses need not share a sense. Simulating subsequent interactions from unmodeled states is deliberately blocked. Numeric validation reuses the existing native contracts; this milestone does not demonstrate arbitrary learned mathematical laws.

## Reproduction

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/action_transfer31.py evaluation/action_transfer_m31.json
PYTHONPATH=. python evaluation/documentation28.py evaluation/documentation_m31.json
PYTHONPATH=. python evaluation/participant_transfer30.py evaluation/participant_transfer_m31.json
(cd cemm_grounded && sha256sum -c ../evaluation/runtime31.sha256)
```

The M30 comparison uses the identical action-transfer script with its runtime on `PYTHONPATH`. `evaluation/changes31.patch` contains runtime and new test changes against M30.
