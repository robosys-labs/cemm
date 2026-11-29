# Milestone 22 — retained operands and owned nominal meaning

## Result

M22 fixes the loss of typed nominal dependencies before clause completion and
repairs the copular path that discarded known property meanings. All **100 tests
pass**, including all 74 unchanged M21 tests. Two autonomous constructed
controls improve from 0/3 to 3/3 source-supported, complete positive obligations.
Reviewed learning transfers to an unseen head, role and copular complement.

The exposed external development sample remains at **1/14** source-supported,
complete semantic obligations. No fresh unrestricted corpus was collected.
Retained structure and diagnostic alignment improve, but this release does
**not** establish reliable unrestricted external comprehension.

Runtime Python increases from 9,014 to 9,244 physical lines: **+230, or 2.55%**.
There are still 24 runtime modules. Both seed files are byte-identical to M21;
no new default vocabulary, external model, dependency or document-specific
sentence rule was introduced.

## Architectural repairs

| Observed defect | Repair | Boundary preserved |
| --- | --- | --- |
| A failed nominal discarded a usable parent relation. | `np()` can return a typed `unresolved_nominal` in the exact native argument role. Clause selection and scope composition retain it through the existing pipeline. | A retained motion is not an assertion that motion occurred. |
| Copular noun descriptions bypassed compositional nominal decoding. | Copular complements and scoped indefinite domains use the shared nominal builder. Native `classify()` applies fully grounded `state_condition` descriptions to their own bearer. | No global substitution of matching kind references; unsupported descriptor applications remain explicit gaps. |
| A guessed compound head could be confused with category evidence. | Shared three-valued compatibility recognizes an incomplete entity operand and preserves conceptual mode separately from semantic type. | Head and expected category are requirements, never positive taxonomy evidence; quantities, references and proposition roles reject the operand. |
| Existing learning targets lost the full dependency or had no exact occurrence. | Retention uses the established nominal target, with the enclosing meaning, attachments, original surface and exact spans. Repeated occurrences share a question without losing distinct spans. | Local head confirmation cannot teach the modifier across new heads. |
| Diagnostic failures did not summarize retained native dependencies. | `diagnosis.pending_operands` reports actual graph paths, enclosing native role requirements, exact source spans and selected nominal origin events. | Discarded attempts cannot become retained obligations or proof roots. |

Admission, occurrence execution and descriptive action projection reject
unresolved nominal dependencies. A native definition may retain an incomplete
scoped description, but cannot project its hole into an asserted action.
Classification refuses to shed an unresolved base dependency while rebinding a
state condition. This is deliberately conservative: partial logical projection
of an otherwise known adjective is not certified by this implementation.

The representation reuses immutable native Atoms, existing source gaps,
transactional candidate selection, reviewed lessons and replay. It introduces
neither a parallel parser nor a new truth store. It is a concrete step toward
composition with incomplete operands, not a universal semantic worklist or a
complete grammar.

## Trace and learning example

For `A machine does not move through blorpy space.`, the retained dependency
identifies the phrase `blorpy space`, path `not[0] -> motion.route`, and the
route role's declared category. It retains the exact compound identity and
candidate head without assigning the head's meaning to the phrase. The retained
negative motion earns no positive proof or committed native-alignment credit.

An explicit `learn_property("blorpy", "cold")` replays the same source through
the ordinary constructor. The restriction stays inside the motion's route and
inside negation. It does not assert that all space is cold. Withdrawing that
lesson restores the typed dependency and removes the dependent supported
meaning. Confirming only `blorpy air -> air` instead teaches that exact compound;
`blorpy water` still needs grounding.

For `A machine is a cold device.`, the native source meaning now contains
`isa(machine, device)` and `cold(machine)`, without `cold(device)`. For
`Heat energy is energy.`, explicit source classification is supported without
inventing heat-energy/heat synonymy or a general interpretation of the modifier.

`trace_examples22.json` contains seven full trace snapshots: before property
review, after review, after withdrawal, the known copula, explicit compound
classification, the remaining external radiation failure, and a scoped definition proving that a
candidate head receives no word-alignment credit.

## Constructed comparison and regression gates

`nominal_controls22.py` declares eight fixed controls and their native positive
and foil obligations independently of decoding results. Exactly the same texts,
queries and review protocol run against immutable M21 and M22. These are exposed
mechanism checks, not a new generalization estimate.

| Measure | M21 | M22 |
| --- | ---: | ---: |
| Autonomous constructed positive obligations | 0/3 | 3/3 |
| Autonomous controls satisfying all positives and foils | 0/2 | 2/2 |
| Reviewed immediate/transfer positive obligations | 8/10 | 10/10 |
| Novel head/role and copular transfer positives | 1/3 | 3/3 |
| Initial typed parent-retention controls | 0/6 | 6/6 |
| Reviewed controls satisfying all positives and foils | 5/6 | 6/6 |
| Replay outcomes unchanged | 1/1 | 1/1 |
| Lesson withdrawal revokes dependent proofs | 1/1 | 1/1 |
| Withdrawal restores typed parent retention | 0/1 | 1/1 |
| Controls rejecting every supported foil at every measured stage | 8/8 | 8/8 |
| Controls avoiding invented entities/events | 8/8 | 8/8 |

Only the explicit property equivalence `blorpy = cold` is taught. Neither the
transfer phrases nor their native answers are supplied as lessons. The two
novel inputs are first read after the lesson. Their availability is therefore
measured with that reviewed word meaning already present. Across the ten actual
text reads, pre-read lexical availability is **62/68 = 91.18%** for all words and
**38/44 = 86.36%** for nonfunction words, in both versions. Per-source counts and
post-review measurements remain separate in the receipts.

Full-episode persisted source support is 2/4 in M21 versus 4/4 in M22; complete
source proofs are 0/4 versus 4/4. M21's later unresolved copular source makes the
episode incomplete before closing it. The evaluator checks outcomes before and
after reopening, and finds no replay change in either version. These numbers
must not be described as a newly repaired persistence defect.

The test suite adds 9 meaning/transfer methods, 14 native-contract methods and
3 dependency-trace methods. All existing M21 test files are byte-identical.
The nine new meaning methods also fail under the original M21 runtime, providing
controlled reproductions of the targeted gaps. Scope, direct admission,
projection, source mapping, malformed operands and retained-parent collision
checks cover the relevant failure boundaries.

Previous controlled results remain **21/21** for the masked development set,
**17/21** for its earlier vocabulary holdout, **20/20** directional cases and
**60/60** native lexical cases. Those are historical controlled suites; this
release runs their controlled portions without presenting them as fresh prose.

## External development evidence and grounded-word accounting

`diagnose22.py` reuses the unchanged twelve sentences, fourteen obligations,
source attribution and four mapped foils from `diagnose21.py`. It scores each
source immediately after reading, allowing ordinary prior document context.
Seed-only answers receive no source-comprehension credit. Every positive needs
source-backed support and a complete verified answer. A sound supported or
conflicting foil fails its probe even when answer coverage is incomplete.
Ten obligations still lack native query mappings and remain failures in the
fixed fourteen-obligation denominator.

| Measure | M21 | M22 |
| --- | ---: | ---: |
| Initial available source words | 71/126 — 56.35% | 71/126 — 56.35% |
| Initial available nonfunction words | 30/85 — 35.29% | 30/85 — 35.29% |
| Conservative native alignment, all words | 1/126 — 0.79% | 3/126 — 2.38% |
| Conservative native alignment, nonfunction words | 0/85 — 0% | 2/85 — 2.35% |
| Fully grounded / partial / unresolved source status | 0 / 1 / 11 | 0 / 2 / 10 |
| Source-supported, complete obligations | 1/14 | 1/14 |
| Sentences satisfying all prespecified obligations | 1/12 | 1/12 |
| Sound supported foils | 0/4 | 0/4 |
| Retained typed nominal holes | 0 | 1 |

**Word availability, retained structure, native alignment and comprehension are
four different measurements.** Availability counts grounded lexical entries,
not correct contextual sense selection. Alignment is an execution-based estimate
with known omissions, not a certified lower bound or independently measured
percentage of correctly understood words. Retention alone receives no semantic
credit. Full independent contextual word-grounding annotation is still absent.

Per-source pre-read availability and resulting source status:

| Archived source / sentence | All words available | Nonfunction words available | M22 status |
| --- | ---: | ---: | --- |
| groundwater 1 | 5/10 (50.00%) | 2/7 (28.57%) | unresolved |
| groundwater 2 | 5/9 (55.56%) | 1/5 (20.00%) | unresolved |
| aquifer 1 | 5/13 (38.46%) | 2/10 (20.00%) | unresolved |
| solar 1 | 8/10 (80.00%) | 3/5 (60.00%) | unresolved |
| solar 2 | 3/9 (33.33%) | 1/7 (14.29%) | unresolved |
| radiation 1 | 7/8 (87.50%) | 4/5 (80.00%) | partial |
| convection 1 | 9/11 (81.82%) | 7/9 (77.78%) | unresolved |
| valley 1 | 3/8 (37.50%) | 0/5 (0.00%) | partial |
| steam 1 | 6/10 (60.00%) | 5/9 (55.56%) | unresolved |
| interest 1 | 7/13 (53.85%) | 2/8 (25.00%) | unresolved |
| interest 2 | 3/8 (37.50%) | 1/6 (16.67%) | unresolved |
| payment 1 | 10/17 (58.82%) | 2/9 (22.22%) | unresolved |

The additional partial source is `Radiation is heat energy that travels through
space.` Its lexical availability is 87.5%, but it still passes neither semantic
obligation. M22 retains the exact `heat energy` dependency at characters
`[13,24)` and the attached motion. The subject `Radiation`, however, is represented
as a scene entity rather than the intended concept. The gold concept queries
therefore receive no credit. This is a concrete remaining identity/mode defect,
not evidence of improved full-sentence comprehension.

## Performance and size

Seven measured repetitions follow one warmup per diagnostics mode. Each run
uses a fresh engine per document. The timer covers `read()` only; initialization,
separate coverage calls and result serialization are excluded. Mode order rotates
within each runtime. These local measurements are not a production throughput
or process cold-start benchmark.

| Total read time for 12 sentences | M21 median | M22 median | Change |
| --- | ---: | ---: | ---: |
| Diagnostics disabled | 71.659 ms | 82.454 ms | +15.07% |
| Diagnostics enabled | 167.062 ms | 130.815 ms | -21.70% |
| Enabled / disabled ratio | 2.331x | 1.587x | |

The optimization skips redundant taxonomy searches for seed words already in
the lexical union and reads actual traceback leaf metadata without formatting
tracebacks or loading source lines. Exact origin filename/function/line behavior
was checked against an isolated M21 copy. Candidate-head metadata inside a
retained definition is explicitly excluded from word alignment, even when the
whole definition is retained as a scoped source description. Added composition still costs time
with diagnostics disabled; that regression is reported explicitly.

Fresh initialization totals for the nine engines are approximately 119–130 ms,
measured separately. Traces contain 226 events and 154,584 compact serialized
bytes in M22, versus 198 events and 128,547 bytes in M21. Native semantic snapshots
after every sentence match between tracing modes in both versions. The snapshot
covers the documented world semantics, not every internal object or proof-trace
byte. Cross-version equality is neither expected nor required because semantics
intentionally changed.

## Remaining priorities and reproduction

The next architectural priorities supported by this evidence are concept/entity
identity resolution independent of sentence-initial capitalization, explicit
binder ownership when applying more general nominal descriptions, and broader
role/attachment composition that preserves ambiguity. Current native application
supports grounded state-condition descriptors; relative, phase and other
descriptions are not automatically interchangeable with classifications.

This release does not solve unrestricted lexical acquisition, nested ordinary
prose, arbitrary discourse reference or all possible noun phrases. Existing
word knowledge cannot substitute for those missing operations.

Run the commands in `README.md` from the package root. `runtime22.sha256` freezes
all 26 runtime files; `evaluation22.sha256` freezes the tests, evaluators and
current evidence. Baseline receipts embed the M21 runtime hashes, and current
receipts embed M22 hashes. `changes22.patch` contains runtime and test changes.
M21 documentation and earlier receipts remain under `evaluation/`.

Journal profile is `grounded-episode/22`; automatic migration of older journals
is not implemented. Re-enter source records and reviewed lessons in a new
journal for a comparison.
