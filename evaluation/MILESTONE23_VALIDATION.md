# Milestone 23 — validation and architectural decisions

## Mechanism

- `concepts.py` derives session handles from existing source claims and retained fragments. A fragment attestation permits reference, not proof. Profiles and native rehearsal do not maintain a duplicate truth store.
- `nominals.py` and `world.py` derive bounded compound specialization only when constituent taxonomy supports a unique head relationship. Exact identity and proof dependencies are retained, including source-backed taxonomy. Unknown modifiers are not inferred to have the head's type.
- `language.py` resolves attested conceptual handles in later reads, uses conceptual identity for mass-noun classifications when no scene witness competes, and retains contextual references. The language adapter is still construction-bounded and does not guarantee full scope resolution.
- The native ontology gains `spatial participant`, with `physical` and `energy` inheriting it. Motion's subject requires that category. Explicit incompatibilities prevent unrelated account/shape/property/digital-object categories being accepted. This is a modeling choice, not a physical law or proof that every energy concept undergoes any specific motion.
- Native rehearsal reports compatible, underdetermined or incompatible role/guard constraints and symbolic conditional effects. It never commits an occurrence or fact. A role requirement is not asserted positive type evidence. No radiation-specific lexical seed, no new English vocabulary.

## Executed tests

107/107 unittest tests passed (12.489 seconds in this run). 98 previous tests unchanged, two prior tests that required heat energy to remain unresolved despite existing taxonomy were changed to test a genuinely unknown modifier, and seven mechanism invariants were added. See `evaluation/test_results23.txt`. Controlled regressions: original 21/21; previous vocabulary holdout 17/21; directional 20/20; reviewed native lexical 60/60. See M23 evaluation receipts. These are previously exposed controlled suites, not fresh unrestricted tests.

## Constructed session development controls

`evaluation/concept_convergence23.json` records per-read initial all-word and nonfunction-word lexical availability, evolving concept profiles, native probes and rehearsal. No explicit vocabulary lessons in four sessions; no actual entities/events introduced. 12/14 fully verified native obligations. Two probes about zorb's later classification and containment are proof-supported but not complete because the earlier unknown verb remains unresolved. Do not count these as complete verified answers. The first radiation sentence has 7/8 available words (87.5%), 4/5 nonfunction words (80%). The first narl sentence has 80% all-word availability; the first zorb sentence has 50%. These tests demonstrate reviewed source-relative concept accumulation without explicit lexical teaching; the examples and gold probes are constructed and exposed. They do not establish arbitrary unknown-word induction. The radiation model represents the source description, not a comprehensive physics definition. Follow-up sentences are constructed assertions, not independently inferred facts.

## Previously exposed unrestricted development sample

Same 12 sources, 14 obligations, 4 mapped foils as M22, via `evaluation/diagnose22.py`. No new external sample was collected. No lessons given. Only 4 of 14 obligations are mapped to native queries; unmapped obligations remain failures, rather than being excluded from the denominator.

| Measure | M22 | M23 |
|---|---:|---:|
| Initially available words | 71/126 (56.35%) | 71/126 (56.35%) |
| Initially available nonfunction words | 30/85 (35.29%) | 30/85 (35.29%) |
| Conservative native word alignment | 3/126 (2.38%) | 4/126 (3.17%) |
| Fully grounded / partial / unresolved | 0 / 1 / 11 | 1 / 1 / 10 |
| Complete source-backed verified obligations | 1/14 | 3/14 |
| Radiation gold obligations | 0/2 | 2/2 |
| Supported mapped foils | 0/4 | 0/4 |

The other five sentences with 40–<80% initial all-word lexical availability remain unresolved. Two other sentences with at least 80% availability remain unresolved. Thus reliable unrestricted external comprehension remains unproven. Alignment is a conservative instrumentation estimate, not contextual correctness. The old water-cycle corpus structural results remain 3 complete / 4 partial / 4 unresolved; the directional benchmark's old external set remains 0 grounded / 1 partial / 6 unresolved. No controlled comparative performance conclusion is made for this milestone.

## Limitations

The session handles reuse exact labels with bounded contextual reference; arbitrary polysemy, nested discourse, broad pronoun/WH-question resolution, open relational induction and unrestricted compositional interpretation remain unsolved. The natural-language question “Where does radiation travel?” still returned unknown in a development check even though its route relation is available via native query. Native rehearsal is typed feasibility checking, not dynamic numerical physics. Journal profile 23 requires replay into a new database; no migration is supplied. The code retains old evaluation receipts for reproducibility; their claims are not automatically current results.
