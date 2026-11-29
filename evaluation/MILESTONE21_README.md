# CEMM Grounded Nucleus — Milestone 21

This release makes meaning construction inspectable and repairs architectural
defects identified from that evidence. It remains an experimental,
source-relative semantic engine. Reliable unrestricted external comprehension
has **not** been achieved.

Standard-library Python; no network, model, or third-party runtime dependency.
The native and English seed files are unchanged from Milestone 20.

## Inspect a failure

```python
from cemm_grounded import Engine

with Engine() as engine:
    engine.read("Heat energy is energy.")
    trace = engine.decoding_trace("u1r1")
    for fault in trace["diagnosis"]["observed_faults"]:
        print(fault["stage"], fault["source_segments"],
              fault["reason"], fault.get("origin"))
    print(trace["initial_coverage"]["available_pct"])
    print(trace["word_integration"]["integrated_pct"])
```

This still-unsupported example exposes both rejected alternatives: the command
reading requires an addressee; the declarative reading cannot ground the bare
compound subject. The trace does not pretend the first exception explains the
whole sentence. By contrast, `Heat is energy.` now selects the valid declarative
meaning even though the command attempt fails.

Each trace contains exact source offsets, typed inputs, frame contracts,
candidate outcomes, retained native values, causal exception links, and the
actual file/function/line of rejection. `diagnosis` is a compact view of observed
faults and retained holes; `events` provides the complete bounded history.
Synthetic or unmapped spans are identified explicitly.

Rejected branches retain diagnostic observations while their entities, claims,
state changes and discourse effects roll back. Diagnostic IDs are never proof
roots. A `committed` trace term belongs to its retained source graph **in the
reported scope**; a term beneath negation, possibility, intention, or an
existential binder is not thereby independently asserted.

## Architectural changes

- **Shared candidate gate.** Force, clause and action-valency selection use
  the same transactional policy. Failed attempts cannot preempt viable ones;
  ambiguous or exhausted searches remain blocking. Equivalent meanings must
  also agree on occurrence, proof provenance, identities, state and time.
- **Consistent conceptual operands.** Bare grounded descriptions use the
  native operand constructor already used by explicit conceptual phrases.
  `Cold air travels through space.` retains the cold restriction on air;
  `Water vapor travels through space.` retains the phase description on water.
  Neither implies that all air is cold or all water is vapor.
- **Scope controls witnesses.** Generic descriptions and auxiliary-negated
  generic descriptions retain conceptual or bound arguments. They cannot
  create concrete world witnesses. Existing explicitly referenced entities
  remain available, and actual ordered events retain their ordinary effects.
- **Actual occurrence contract.** An occurrence requires a positive atomic
  event with registered, nonprovisional event bearers. Scoped variables and
  kind-level controllers cannot masquerade as actual events. Concept-valued
  non-bearer arguments remain valid. Admission and independent audit apply
  the same declared bearer requirements.
- **Grounding-aware diagnostic reporting.** Pre-read lexical availability and
  a separate conservative source-word/native alignment estimate accompany
  traces. Neither substitutes for source-attributed semantic obligations.

No vocabulary expansion, document-specific example rules, or second parser was
added. The English adapter still has substantial construction and lexical-sense
limitations; the trace exposes these rather than certifying unsupported prose.

## Word percentages

`initial_coverage` counts raw orthographic source words before the read. It
reports all-word and nonfunction lexical availability, not contextual sense
selection. Unknown words remain in the nonfunction denominator. A contraction
or hyphenated word is one source word; punctuation is excluded.

`word_integration` is a separate execution-based estimate. It counts available
words aligned through selected primitive nominal or predicate operations to
retained native terms. It preserves polarity and scope, and never fills an
entire parent span just because parsing succeeded. Grammar, phase aliases,
morphology, instance names and some binders remain incompletely instrumented;
the percentage can undercount and is not a mathematically certified lower
bound or an independent translation score. Primitive alignment currently covers
the English adapter; native-adapter text can show zero alignment despite a
successful decode. Direct native API inputs have no text-word denominator.

The evaluation keeps every prespecified human obligation in the denominator,
requires a proof attributable to the evaluated source, and treats any sound
supported foil as a failure even if answer coverage is incomplete.

## API and command line

`Engine(diagnostics=True, trace_limit=1024)` is the default. The event limit is
per source, configurable from 1 to 8192. Truncation is explicit and cannot
change semantic decisions. Use `Engine(diagnostics=False)` to disable tracing.
Reports are read-only copies and are rebuilt deterministically from the current
journal revision; they are not historical snapshots of earlier teaching.

```sh
python -m cemm_grounded
```

Then send JSON lines:

```json
{"op":"read","text":"Cold air travels through space."}
{"op":"decoding_trace","input_id":"u1r1"}
{"op":"grounding_report"}
```

CLI options include `--no-diagnostics`, `--trace-limit`, `--db`,
`--chronological`, and `--language-adapter`.

## Validation and reproduction

```sh
python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime21.sha256
sha256sum -c evaluation/evaluation21.sha256
PYTHONPATH=. python evaluation/diagnose21.py evaluation/reproduced_diagnostic21.json
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced_masked21.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_prior_holdout21.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/reproduced_directional21.json
PYTHONPATH=. python evaluation/generalization19.py evaluation/reproduced_native21.json
```

See `VALIDATION.md` for measured results, limitations, overhead and the exact
comparison protocol. The unchanged 12-sentence M20 prose sample is exposed
development data, not a fresh holdout. No new unrestricted corpus was collected
for this release. All earlier receipts and M20 documentation are retained.

Journal profile: `grounded-episode/21`. Earlier journal profiles are rejected;
there is no automatic migration. Re-enter prior source records and reviewed
lessons into a new journal when comparing versions.
