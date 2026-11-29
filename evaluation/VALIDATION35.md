# CEMM Grounded Milestone 35 — recursive quantitative meaning and temporal progression

## Scope and evidence

M35 addresses the exposed NASA corpus from M34. This is a development comparison, not an unseen test. `evaluation/postfreeze35.py` corrects the thermal-level, temporal progression and algebraic native probes; the original M34 evaluator and receipts are retained. Both runtimes were executed with the revised evaluator. A pass requires verified complete source support and no sound support for the false foil. Unmapped obligations count as failures; source-only evidence excludes seed-only answers. Each document has its own session; sentences within a document share context. No per-document lessons are used.

| Selected source obligation | M34 | M35 |
|---|---:|---:|
| Gravity is a force | 0 | 0 |
| Attraction reduces separation of two participants (unmapped) | 0 | 0 |
| Cloud formation linked to cooling and condensation | 0 | 0 |
| Upward movement of warm vapor through Earth's atmosphere | 0 | 1 |
| Temporal relationship between rising vapor and cooling air | 0 | 1 |
| Squared orbital period proportional to cubed semi-major axis | 0 | 1 |
| Total | 0/6 | 3/6 |

Five mapped obligations, zero supported mapped foils in either runtime. M35 source statuses: three grounded, two partial. `evaluation/nasa_m34_corrected.json`, `evaluation/nasa_m35.json` contain native claims, exact source excerpts/URLs, gaps, query/foil results, traces and timing. The gravity-relative-clause and unknown condenses action remain unresolved; the cloud probe also needs scope review. No claim of complete unrestricted prose understanding.

## Runtime changes

- `core_seed.json`: numerical-expression type, typed orbital and elevation vocabulary, inherited units, owned-property and power-expression relational contracts. No orbital law is seeded. These vocabulary additions were guided by the exposed NASA text; they are not evidence of blind vocabulary acquisition.
- `language_en.json`, `language.py`: bounded recursive nominal expressions (squares, cubes, proportionality), explicit/nested property ownership, unique contextual possessive, unknown property retention, and typed progressive comparatives on directional motion. Existing scope composition runs first; unlicensed ownership is not guessed. Depth bounded to 12. Language forms are adapters to native operators, not sentence-specific answers.
- `relational.py`: inherited quantitative units and proof obligations for the grounded property leaves and bounded powers. Later definition evidence can ground the earlier retained numerical relationship. Withdrawal removes that support.
- `quantities.py`, `computation.py`: exact bounded positive-integer powers, canonical dimensional arithmetic, owned-property lookup in an explicitly supplied hypothetical state. Exponents 1–8, dimensional exponents bounded at 64, numeric bit budget 4096. Unknown powered units rejected.
- `session.py`: `Engine.rehearse_proportion` verifies the source-supported relationship, requires compatible units and exact property ownership, and compares the two expressions' dimensionless scale factors between explicit reference and scenario states. Missing operands, incompatible units, unsupported relationship and zero reference are rejected. Discrepancy yields a structured question; neither state is committed. No coefficient, sufficient conditions, causality, actual event or unknown operand is inferred.
- `inspection.py`: numeric lexical candidates included in diagnostics. Profile `grounded-episode/35` requires replay of earlier journals; no automatic migration.

The progressive-motion implementation expresses increasing elevation during decreasing air temperature, not a numerical lapse rate or causal law. It is bounded to the supported typed motion and comparative forms.

## Tests of acquired meaning and hypothetical computation

Six new tests in `tests/test_numeric_grounding35.py`:

1. Recursive dimensional powers and rejection of invalid exponents/units.
2. Source acquisition of nested orbital ownership, foil rejection, correct scale comparison (hypothetical reference 1 day and 1 km, scenario 8 days and 4 km yields scales 64 and 64); 7 days and 4 km gives scales 49 and 64 and a discrepancy question. These are illustrative numbers, not physical orbital measurements. Comparable applicability conditions are assumed, not inferred. State remains unchanged; source withdrawal blocks reuse.
3. `zindle` is not seeded. CEMM retains the stated proportionality involving a container's zindle and the squared speed of a vehicle, initially partial. A later source statement classifies zindle as length; the earlier statement becomes verified and can be rehearsed (5 m at 1 m/s, 20 m at 2 m/s). Historical snapshots, journal replay, and withdrawal preserve the evidence boundary. This is controlled transfer, not a published passage.
4. Temporal progression is verified without asserting a causal relationship or event occurrence.
5. Conditional and negated relationships and invalid owner resolution do not assert an unconditional relationship.
6. Nested square/cube composition works beyond the orbital example.

## Additional fresh external-prose diagnostic

After final runtime freeze, `evaluation/fresh35.py` was fixed and executed, with no further runtime changes. The sources were purposively selected and inspected during development; this is a new-text diagnostic, not a randomized or blinded evaluation. Three isolated sentences and selected obligations, with surrounding source conditions not supplied to the runtime. These probes require implicit ownership in two cases and do not establish entire sentence comprehension. All three were mapped; 0/3 verified and zero mapped foils supported.

| Subject (exact excerpts and URLs in script/receipt) | Result | Recorded blocker |
|---|---|---|
| Physics Classroom: stopping distance vs squared vehicle speed | Unresolved | `numeric_property_owner_required` |
| UT Austin: gas volume vs gas amount | Partial | `open_relational_grounding` (amount not grounded as quantitative property) |
| NASA JPL: water level and temperature rise | Unresolved | `unconsumed_action_arguments:property_change` |

The first two are evidence of incomplete quantitative relation generalization; the third also tests implicit ownership and temporal scalar composition. The isolated sentences omit applicability conditions or contextual antecedents; a future evaluator should use full paragraph context and independently adjudicate implicit roles, not reward unsupported assumptions. `evaluation/fresh35_m35.json` preserves the actual failures. No runtime tuning was performed to improve this result.

## Final regression results

- All 205 unit/invariant tests pass, including 199 prior tests and six new tests. `evaluation/test_results35.txt`: 39.370 s elapsed (uncontrolled timing; not a performance comparison).
- Original documentation development corpus 10/10, USGS development corpus 6/6, revised NASA development corpus 3/6, fresh three-sentence diagnostic 0/3. Zero supported mapped foils across these corpora.
- Observation transfer 16/16; conditional action transfer 12/12.
- Runtime Python LOC 11,584 -> 11,726 (+142, +1.23%). No new runtime dependencies/modules. The current runtime remains substantially larger than the initial aspirational small nucleus.
- Final runtime hashes in `evaluation/runtime35.sha256`; evaluator hashes in `evaluation/postfreeze35.sha256` and `evaluation/fresh35.sha256`.

## Reproduce

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime35.sha256
sha256sum -c evaluation/postfreeze35.sha256
sha256sum -c evaluation/fresh35.sha256
PYTHONPATH=. python evaluation/postfreeze35.py /tmp/nasa_m35.json
PYTHONPATH=. python evaluation/fresh35.py /tmp/fresh35_m35.json
PYTHONPATH=. python evaluation/documentation33.py /tmp/documentation_m35.json
PYTHONPATH=. python evaluation/fresh34.py /tmp/fresh_m35.json
```

## Priorities

P0: preserve an unresolved owner/quantity/concept in a source graph and resolve it from subsequent grounded context with explicit evidence; support noun/action identity of acquired processes (e.g., condensation/condense) without asserting arbitrary lexical similarities; native multi-participant separation/attraction; compose generic scalar transitions within temporal scope and retain duration/rates/conditions only when supplied. Extend quantitative relationships beyond positive integer powers/proportionality and compare multiple observational models without treating correlation as causation. P1: route simulation discrepancies through shared resumable incomplete-meaning resolution, then test full paragraphs from independently selected sources. General symbolic solving, autonomous evidence retrieval, multi-variable causal model discovery, and unrestricted comprehension are not yet demonstrated.
