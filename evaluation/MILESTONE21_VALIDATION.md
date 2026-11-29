# Milestone 21 — trace-driven architecture repairs

## Result and scope

Milestone 21 adds inspectable execution evidence and repairs candidate
selection, conceptual operand routing, generic witness scope and native
occurrence admission. All 74 invariant tests pass. Four deliberately exposed
architecture controls improve from 0/4 in M20 to 4/4 in M21.

The same 12-sentence unrestricted development sample remains at 0 fully grounded,
1 partial and 11 unresolved. One of 14 prespecified obligations has a complete,
source-attributed verified answer. This release does not demonstrate reliable
unrestricted external comprehension, and these results are not a new holdout.

Runtime Python grows from 8,438 to 9,014 physical lines (+576; 6.83%). There are
24 runtime modules rather than 23; the added module records diagnostics. The
meaning algebra and proof store are shared with the existing engine. Both seed
files are byte-identical to M20; no external model, dependency or domain-specific
sentence example was added to the runtime.

## Defects isolated and repaired

| Defect | Reproduction / evidence | Repair and resulting behavior |
|---|---|---|
| Early branch preemption | `Heat is energy.` entered the imperative recognizer because heat is also a verb, then stopped at a missing addressee. | Command and declarative candidates run in isolated worlds and pass through one gate. The viable declarative source meaning is retained. Genuine commands retain request force. |
| Inconsistent conceptual subject routing | With 100% lexical availability, `Cold air travels through space.` and `Water vapor travels through space.` proposed learning air/vapor as verbs. Direct calls to the existing native operand builder already produced valid descriptions. | Whole-clause construction now offers grounded descriptive operands through that same builder. Restrictions and physical forms stay on their own bearers; no blanket state assertion is projected. |
| Generic witness leakage | `A person opens a door.` chose a kind-level person but created an actual door. Negated present clauses also disagreed with positive generic scope. | Native conceptual-bearer provenance controls argument scope. The door remains a bound argument, with no concrete entity/event. Present auxiliary negation keeps the same subject mode. Explicit existing entities remain resolvable. |
| Incomplete occurrence validation | A scoped existential could retain occurrence=True without an event; acquire_state could create an event whose controller was only the kind water. | Actual occurrences require a positive atomic frame and registered, nonprovisional bearers. Subject/controller, write targets, may-change targets, affected state participant and property bearer derive from native contracts. Conceptual non-bearer arguments remain valid. |
| Order-dependent candidate commitments | Equal proposed graphs could conceal differing entities, proof trace phases, or time-dependent state. | The shared gate compares meaning, occurrence and the full semantic world, excluding diagnostic observations/configuration. It preserves ambiguity if commitments differ and propagates exhausted/ambiguous resolution. |
| Unobservable rejected candidates | Exceptions were swallowed or reduced to errors[0]; rollback discarded the evidence needed to explain the failure. | A bounded observation journal survives rollback, while selected-event membership follows semantic transactions. Original source ownership and actual exception propagation remain visible. |

The alternate M16 exploration contributed a useful design principle: candidate
eligibility, source ownership and contract validity must be explicit. Its
parallel perception parser was not imported. The normal English adapter and
native proof pipeline remain the execution path.

## Trace contract

`Engine.decoding_trace(input_id)` returns a read-only copy with:

- Exact raw character positions, normalized token ownership and shared original
  spans for contraction expansions. Generated/unobserved spans are marked.
- The executed stage, component, input operands, default scope/type options,
  frame role contract, native output and rejection reason.
- Parent events, actual same-exception propagation and all observed rejected
  alternatives contributing to a failed selection.
- File, function and line of the original rejection. The compact `diagnosis`
  view exposes those observations without inventing a root-cause taxonomy.
- Selected/discarded/rejected disposition and source-graph membership paths.
  A committed member under negation or another scope is not an independent fact.
- Pre-read lexical coverage and a separate word/native alignment estimate.
- Explicit truncation, event budget and dropped-event count.

The default is 1,024 events per source; the configurable range is 1–8,192.
Truncation is diagnostic only and cannot resolve semantic ambiguity. Traces can
be disabled; they never become proof roots or semantic input. Reopen and lesson
replay reconstruct deterministic traces for the current revision. Later lessons
can change replayed pre-read availability; historical evaluation therefore
captures coverage at the actual read, as this evaluator does.

Example remaining failure: `Heat energy is energy.` has 100% lexical
availability but 0% recorded native alignment. The diagnostic names both the
failed command branch and the exact bare nominal `Heat energy` rejected by
`Grounder.np`. It does not claim the phrase is fully understood because its
individual words are known.

Example nucleus rejection: `Water became cold.` reaches native acquire_state
with `subject = Ref('water', 'kind')`. The error reports
`occurrence_requires_grounded_roles` and `unregistered_bearers: subject`.
No entity, event or effect is committed. An explicitly introduced actual water
entity can still participate in that event. The independent audit rejects a
forged kind-level occurrence receipt as well.

## Evaluation protocol and scoring corrections

The M20 archive is the immutable comparison baseline. `diagnose21.py` runs
unchanged excerpts and human obligations from `generalization20.EXTERNAL`
against both versions. These sentences were exposed before implementation.
No new unrestricted corpus was collected, no teaching was supplied, and no
sentence was removed based on its result. Four architecture controls are
reported separately; they are development checks, not generalization estimates.

The evaluator now distinguishes:

1. A sound proof in the current engine.
2. A proof attributable to the evaluated source through audited projection.
3. A complete replay-verified answer with supported, nonconflicting status.

Seed-only support receives no source-comprehension credit. The source-specific
reasoner uses the same canonical native normalization. A conflict cannot pass a
positive obligation. A sound supported or conflicting foil invalidates the case
even if the answer is incomplete. All 14 human obligations remain in the
denominator, including the 10 not mapped to native queries. Only four positive
and four foil probes are mapped, so the foil result has narrow coverage.

Each source is scored immediately after reading it, with ordinary prior document
context available. This differs from some historical end-of-document scoring;
the newly generated M20 and M21 receipts use exactly the same protocol.
Runtime fingerprints, evaluator hashes and exact source URLs/text are embedded
in the receipts. Replay verification validates source-relative inference, not
the external truth or linguistic completeness of the source translation.

## Measured results

| Measure | M20 baseline | M21 |
|---|---:|---:|
| Architecture controls | 0/4 | 4/4 |
| Fully grounded development prose | 0/12 | 0/12 |
| Partial / unresolved | 1 / 11 | 1 / 11 |
| Source-supported complete obligations | 1/14 | 1/14 |
| Mapped supported foils | 0/4 | 0/4 |
| Invariant tests | 44 original tests | 74/74, including all original tests |
| Prior controlled development | 21/21 | 21/21 |
| Prior vocabulary holdout | 17/21 | 17/21 |
| Prior directional cases | 20/20 | 20/20 |
| Prior native lexical cases | 60/60 | 60/60 |

Across the 12 exposed sentences, 71/126 raw words are lexically available
(56.35%). Nonfunction availability is 30/85 (35.29%). These values are identical
for M20 and M21. The M21 word/native alignment estimate is 1/126 (0.79%); the
aligned word is the copula in the partial fog classification. This deliberately
strict alignment does not count the opaque category labels as understood.

| Sentence | All-word availability | Nonfunction availability | Actual observed rejection / result |
|---|---:|---:|---|
| Groundwater analogy | 50.00% | 28.57% | category: invalid_kind |
| Groundwater occupies spaces | 55.56% | 20.00% | nominal: missing_reference:entity |
| Slow groundwater movement | 38.46% | 20.00% | role_binding: ambiguous_role_boundary:move |
| Sun superlative | 80.00% | 60.00% | category: nominal_budget |
| Sun diameter | 33.33% | 14.29% | nominal: missing_reference:entity |
| Radiation definition | 87.50% | 80.00% | predicate: copular_complement_unresolved |
| Convection comparison | 81.82% | 77.78% | category: nominal_scope_unresolved:warm air naturally |
| Valley fog classification | 37.50% | 0.00% | partial taxonomy, source-backed probe verified |
| Steam fog formation | 60.00% | 55.56% | clause: unknown_action:fog |
| Credit-card rate convention | 53.85% | 25.00% | category: invalid_kind |
| APR designation | 37.50% | 16.67% | attachment: designation_label_unresolved |
| Credit balance definition | 58.82% | 22.22% | category: unresolved_nominal:credit balance |

There are five category-level causal rejection origins, two nominal-reference
origins, and one each in role binding, predicate construction, clause assembly
and attachment. These are observed execution sites, not a claim that each is
the sole linguistic root cause. Multiple failed alternatives can produce more
origins than sentences. No trace in this diagnostic corpus was truncated.

## Grounded-word interpretation

Raw lexical availability measures whether a source word has at least one known
candidate binding. It cannot establish that the right sense or attachment was
chosen. Known grammar is excluded from the nonfunction denominator; unclassified
unknown words remain in that denominator.

The new alignment percentage counts selected primitive nominal/predicate
bindings whose outputs survive in retained source graphs. It respects signed
properties and scoped membership. Clause-wide parent spans cannot credit a
word merely by finding a matching descendant. Unknown words are never credited
through that shortcut. Grammar, phase aliases, morphology, instance names and
some binder/domain bindings remain incompletely instrumented. Consequently the
metric is an estimate, can undercount, and is neither independent contextual
certification nor a proven mathematical lower bound. A low estimate is not a
claim that all uncounted words lack semantics. Primitive alignment currently
covers the English adapter; successful native-adapter text can therefore report
zero aligned words. Direct native API inputs have no text-word denominator.

## Performance

The same 12 sentences were measured five times per mode, with fresh engines per
original document and no concurrent benchmark work. Initialization, explicit
evaluation coverage, reporting and proof checks are excluded from the read
timer; diagnostic capture performed inside read is included.

| Runtime / mode | Median total read time, 12 sentences |
|---|---:|
| M20 | 44.650 ms |
| M21, diagnostics disabled | 81.355 ms |
| M21, diagnostics enabled | 187.660 ms |

Tracing costs 2.307 times the disabled M21 read time on this sample. The changed
semantic path with tracing disabled costs 1.822 times M20, so this release
does not claim a speed improvement. Relative to M20, the default traced path
costs 4.203 times as much. The extra isolation, candidate accounting and source
instrumentation have measurable cost and remain optimization work.

Every repetition/mode produced the same semantic digest on this exposed corpus,
including M20. Enabled diagnostics produced 198 events and 128,547 bytes of
compact serialized reports; no trace was truncated. `profile_m20.json` and
`profile_m21.json` retain per-run measurements and fingerprints, and
`profile21.py` reproduces the measurement. These small local measurements are
not production throughput guarantees.

## Reproduce and inspect

The commands in README reproduce tests and current-runtime receipts. To compare
the baseline, unpack the original M20 ZIP separately and run the absolute path
of M21's `evaluation/diagnose21.py` with PYTHONPATH pointing to M20, from a working
directory outside either package. This avoids importing the wrong runtime from
the current directory. Each receipt records the imported profile and file hashes.

`runtime21.sha256` identifies all current Python/seed runtime files.
`evaluation21.sha256` identifies the evaluator, profiling script, fixed corpus
and tests. `trace_examples21.json` contains nine inspectable architecture examples.
`changes21.patch` provides the runtime/test/document diff from M20. The historical
M20 freeze manifests identify M20 and are not expected to validate the M21 runtime.

## Remaining architectural work

The new observation layer isolates several failure boundaries but does not
replace the English adapter with a general incremental meaning solver. Bare
compound interpretation, nested nominal restrictions, pre-predicate modifier
ownership, measurement/superlative operands and paragraph reference continuity
still fail in the exposed prose. Vocabulary expansion alone will not address
these construction failures, and recognition percentage alone cannot establish
whether a word's required sense exists.

The next structural step is to retain typed incomplete nominal/proposition
operands before full clause closure and revisit their dependencies without
promoting unsupported content. That work remains unimplemented. Current
diagnostics record candidates and rejected operations; they do not automatically
repair an arbitrary failure or establish reliable unrestricted comprehension.
