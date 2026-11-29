# CEMM Grounded Milestone 27 — relational model transfer

## Scope and architectural change

M26's acquired-model simulator only projected a guard and effect onto the same conceptual bearer. M27 extracts source-backed top-level guarded models with distinct category operands and binds them to hypothetical entities. Single-bearer models apply independently; unique candidates bind automatically; multiple candidates require explicit `model_groups` associations. There is no implicit Cartesian product or claim of learned pairing. The existing native proof and effect systems are reused. Logical conclusions remain deductions, explicit state results are writes, and supported native nonstative action consequents execute at most once per distinct bound action in a scenario. This does not imply a repeated transfer rate or elapsed time.

`transitions.py` exposes typed bearer/slot/value rows; `concepts.py` binds and rehearses models, preserving missing guards and ambiguous/competing effects; `session.py` accepts grouping; `language.py` and `language_en.json` support a typed quantity operand for the existing volume-transfer contract. Exact quantity and unit constraints, atomic updates, and conservative handling of overlapping writes are retained. The core seed is unchanged; the English adapter gains quantity-transfer valency and an `l` unit spelling. Journal profile 27 requires replay of older journals. No new runtime modules or dependencies. Runtime Python LOC: 10,345 -> 10,457 (+112, 1.08%); 25 modules. See `evaluation/changes27.patch`.

## Tests and reproducibility

From the release root:

```sh
PYTHONPATH=. python -m unittest discover -s tests -v
(cd cemm_grounded && sha256sum -c ../evaluation/runtime27.sha256)
```

The runtime was frozen before the new constructed trial and the documentation diagnostic. Both evaluators, runtime hashes, source excerpts, per-sentence coverage, proof/simulation receipts and baseline results are included. All 150 tests passed (139 retained, 11 new; see `evaluation/test_results27.txt`). The new checks cover distinct bearers, conjunctions, inference vs writes, ambiguous/missing bindings, native action guards, conservation, missing/insufficient quantity, overlapping effects, pending overlap, withdrawal and scope. No tests removed. Previous control suites were rerun and retain their reported scores: 21/21, 17/21, 20/20, 60/60, 24/24, and 12/12 for the M26 model-transfer control.

## Constructed transfer experiment

`evaluation/relational_transfer27.py` compares 12 generated sessions using new concept labels, two independent scenario groups and source-acquired rules. No explicit lexical lessons or manually installed rules. Initial scenario states and group associations are supplied by the caller. M26 does not implement the grouping interface; this is a capability comparison, not a matched decoder-only test.

| Scenario | M26 | M27 |
|---|---:|---:|
| Cross-bearer transitions | 0/4 | 4/4 |
| Inference-to-transition | 0/4 | 4/4 |
| Quantity transfer | 0/4 | 4/4 |
| Total | 0/12 | 12/12 |

M27 passes all first and second predictions, independent-pair checks, source-model checks, absence of actual effects and ambiguity detection (12/12 each). Pre-read lexical availability: M27 288/312 = 92.31%; nonfunction 124/148 = 83.78%; M26 287/312 = 91.99%, 123/148 = 83.11%. First classification statements are 80% lexically available. Availability is not contextual understanding. Source receipts establish what was described, not real-world physical truth. JSON: `relational_transfer_m27.json`, `relational_transfer_m26_comparable.json`.

## External text

The previous 12-, 5-, and 6-sentence corpora remain 3/14, 0/11 and 3/10 verified obligations. Initial lexical availability is respectively 56.35%, 65%, 78.46%; nonfunction availability 35.29%, 38.24%, 60%. These are regression samples, not independent holdouts.

A new purposively selected five-sentence DOE/NASA technical-documentation diagnostic uses unchanged excerpts, selected after runtime freeze, with no teaching. Both M26 and M27 yield 0/10 verified obligations (4 mapped, 6 unmapped), one partially retained sentence and four unresolved. No mapped foil is supported; this does not establish a general false-positive rate. Overall pre-read availability 44/65 = 67.69%; nonfunction 21/42 = 50%. Every sentence's availability and trace are in the JSON results.

| Topic | All-word availability | Content availability | Verified | M27 trace |
|---|---:|---:|---:|---|
| Geothermal heat pump transport | 81.82% | 77.78% | 0/2 | source_meaning_unresolved |
| AC/refrigerator classification | 72.73% | 62.50% | 0/2 | nominal_budget |
| Ground-source heat pump exchange | 70.59% | 50.00% | 0/2 | unresolved_nominal_modifier, unknown_action:exchanges |
| Spacecraft battery charging | 66.67% | 33.33% | 0/2 | function_word_in_predicate:from |
| Hubble power control | 50.00% | 22.22% | 0/2 | nominal_budget |

Evaluator: `evaluation/documentation27.py`. Results: `documentation_m27.json`, `documentation_m26_comparable.json` (source URLs included). No generalization claim for arbitrary unrestricted prose. No comparative latency claim: regression runs were concurrent.

## Remaining limitations and next priority

The native simulator now supports a bounded class of learned multi-entity interaction models, not arbitrary causal discovery or physics. Role binding uses distinct exact category operands, not two roles of the same category in one rule, and explicit grouping is necessary where identity is ambiguous. Numeric transfers require known native operation contracts; repeated actions, time/rates and independently learned physical laws are not implemented. Overlapping writes are conservatively disputed. The major bottleneck remains acquiring reusable role and causal structures from ordinary descriptive prose rather than explicit if/then statements. Next work should connect independently grounded process, resource, participant, location and purpose fragments, retaining incomplete dependencies; then distinguish descriptive capability, conditional operation, occurrence and temporal process before simulating. Prioritize native semantic closure and targeted questions over additional sentence-specific patterns. A fresh external test must measure pre-read lexical coverage and source-supported obligations separately.
