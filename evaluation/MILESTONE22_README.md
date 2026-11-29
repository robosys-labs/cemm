# CEMM Grounded Nucleus — Milestone 22

Milestone 22 retains typed incomplete nominal operands inside their native
parent meanings and fixes a shared nominal-composition defect. It remains an
experimental, source-relative semantic engine. Reliable unrestricted external
comprehension has **not** been demonstrated.

Standard-library Python; no network, model, or third-party runtime dependency.
The native and English seeds are byte-identical to Milestone 21. The existing
term algebra, parser, proof store, transaction gate and reviewed-learning journal
remain the execution path.

## What changed

Previously, `Blorpy air travels through space.` lost the complete motion graph
when the subject could not be resolved. It now retains a motion whose subject
is an `unresolved_nominal` operand. The operand contains the exact compound
identity, candidate head, expected category, conceptual mode, original surface
and source offsets. This preserves a reviewable dependency; it does not assert
that blorpy air is ordinary air or that the motion occurred.

Previously, `A machine is a cold device.` flattened the complement into an
opaque `cold device` kind. Copular complements and scoped indefinite arguments
now use the same nominal constructor as other conceptual operands. The native
classification operation applies a fully grounded state restriction to its own
bearer, producing `isa(machine, device)` and `cold(machine)`. It does not infer
`cold(device)`.

The classifier follows the declared `state_condition` contract. It changes
only the condition's bearer roles, preserves negation and logical joins, and
refuses unsupported descriptors or unresolved base dependencies. It is not a
universal application operation for every relative or noun phrase.

An explicit classification such as `Heat energy is energy.` can supply a
source-backed relation between exact concept identities. This does not make
heat energy a synonym for heat or explain the meaning of its modifier.

## Inspect and resolve a dependency

```python
from cemm_grounded import Engine

with Engine() as engine:
    engine.read("A machine does not move through blorpy space.")
    trace = engine.decoding_trace("u1r1")
    for item in trace["diagnosis"]["pending_operands"]:
        print(item["source_span"])       # exact source phrase and offsets
        print(item["paths"])             # not[0] -> motion.route
        print(item["requirements"])      # declared native role categories
        print(item["origin_events"])     # selected nominal-construction events

    print(trace["initial_coverage"]["available_pct"])
    print(trace["word_integration"]["integrated_pct"])
    print(engine.learning_targets())

    # Explicit reviewed lexical teaching, followed by replay of the same source.
    engine.learn_property("blorpy", "cold")
    print(engine.decoding_trace("u1r1")["diagnosis"]["pending_operands"])
    engine.withdraw_lesson("blorpy")     # restores the unresolved dependency
```

The existing nominal-head question remains available for local compound
confirmation. Confirming `blorpy air -> air` does not teach a general meaning
for `blorpy`; `blorpy water` remains unresolved until separately grounded.
A reviewed property lesson can transfer through the shared constructor to a
new head, argument role or copular complement. Learning, withdrawal and reopening
the journal rebuild the same source-relative meanings.

## Native safety and diagnostic contract

An incomplete nominal has conceptual mode but unknown semantic type. Its
candidate head and expected role category are never positive category evidence.
Structural roles such as quantities, explicit references or propositions reject
it. Nested relational descriptions remain incomplete. Admission, occurrence
execution and descriptive projections cannot silently turn the operand into
an asserted fact.

The hole stays inside the role that depends on it. Existing scope-aware partial
retention can still preserve independently assertable siblings. Negation,
modality, reports, conditionals, purposes and existential domains keep their
original ownership. A retained graph is not a complete assertion or proof.

`Engine.decoding_trace(input_id)` remains read-only and bounded. It includes
exact execution origins, rejected alternatives, candidate dispositions and
source-scope membership from M21. M22 adds `diagnosis.pending_operands`: exact
retained paths, declared enclosing role requirements, source spans and selected
origin events. Missing or truncated event observations are explicit; retaining
the native dependency does not require a complete diagnostic event log.

Diagnostic IDs never become proof roots. `committed` means membership in the
reported source scope, not an independently asserted child. Traces are rebuilt
for the current journal revision, not historical snapshots of prior teaching.

## Word percentages and evaluation

Every M22 external and constructed evaluation records raw source-word lexical
availability before each actual read. It reports both all-word and nonfunction
numerators, denominators and percentages. Unknown words remain in the
denominator. Contractions and hyphenated forms count as one source word;
punctuation does not count.

Lexical availability is not contextual grounding. The execution-based native
alignment estimate remains separate and conservative; it can undercount
grammar, morphology, names, binders and phase aliases. It is neither a certified
lower bound nor independent translation accuracy. Typed-hole retention also
receives no alignment or comprehension credit merely for retaining words.

Comprehension scoring requires source-attributed positive proof and complete
verification, with sound supported/conflicting foils rejected. The unchanged
12-sentence external sample is exposed development material. All 14 original
obligations remain in its denominator, including 10 without native query
mappings. No new unrestricted corpus was collected for this release.

## Running and reproducing

From this directory:

```sh
python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime22.sha256
sha256sum -c evaluation/evaluation22.sha256
PYTHONPATH=. python evaluation/diagnose22.py evaluation/reproduced_diagnostic22.json
PYTHONPATH=. python evaluation/nominal_controls22.py evaluation/reproduced_controls22.json
PYTHONPATH=. python evaluation/profile22.py evaluation/reproduced_profile22.json --repeats 7
python -m cemm_grounded
```

The CLI accepts JSON lines, including:

```json
{"op":"read","text":"Blorpy air travels through space."}
{"op":"decoding_trace","input_id":"u1r1"}
{"op":"grounding_report"}
```

`Engine(diagnostics=False)` disables observation. The default event limit is
1,024 per source, configurable from 1 to 8,192. CLI options include
`--no-diagnostics`, `--trace-limit`, `--db`, `--chronological` and
`--language-adapter`.

See `VALIDATION.md` for measured outcomes, comparable baselines, profiling and
remaining architectural limits. Earlier source receipts and documentation are
retained under `evaluation/`.

Journal profile: `grounded-episode/22`. Earlier profiles are rejected; there is
no automatic migration. Re-enter earlier source records and reviewed lessons
into a new journal when comparing versions.
