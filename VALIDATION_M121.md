# M121 — Native dependency retention and qualified external-prose readout

## Outcome

M121 implements the repair set motivated by the M120 causal investigation. It retains native meanings that were previously lost at nominal, clause, reference, and query boundaries; exposes their actual unresolved dependencies; and supports more qualified answers and source-driven learning through the existing World, native terms, dependency graph, and journal.

**350 tests pass, including all 305 unchanged existing tests and 45 new tests.** The unchanged original external corpus improves from **9 correct / 3 partial / 12 missed / 1 incorrect** to **9 correct / 4 partial / 11 missed / 1 incorrect**. Its **six proof-verified supported answers remain six**. The substantial construction changes do not establish broad general comprehension.

The original Rabbit passage separately gains two useful partial answers after learning only two explicit past-tense declarations. The additional NOAA passage gains a conditional measurement-list answer. Neither result is counted as a new verified fact.

## What changed in the unified layer

| Layer | Implemented behavior | Main files |
|---|---|---|
| Source identities | Exact mention-span bindings; historical ownership dependencies; separate repeated pronouns; source speakers; generic plural continuation; explicit sparse-context qualifications | `meaning_graph.py`, `meaning_search.py`, context portions of `continuous_meaning.py` |
| Reference construction | Existing native `Domain` objects retain separate variables and candidate sets when enumeration would exceed the local branch limit; local role constraints filter only proven incompatibilities | `grounding.py`, `language.py`, `meaning_graph.py` |
| Nominal operands | Unknown OF/FOR relations, compound modifiers, counted members, and described destinations remain native operands with precise open dependencies; known relations retain precedence | `reading.py`, `language.py` |
| Clause composition | Nested coordination, attributed quote islands, fronted modifiers, HAVE + TO, and source/query modal and marked-argument ownership retain scope | `composition.py`, `language.py`, `reading.py` |
| Partial readout | Source examples, unknown relation evidence, collection members, and generic temporal matrix descriptions expose their qualifications | `continuous_meaning.py` |
| Learning | Explicit irregular forms can be learned before their base meanings; native unresolved actions and local nominal constructions remain acquisition/clarification targets; contradictory form evidence blocks admission | `external_learning.py`, `continuous_meaning.py` |

No seed resource, existing test, or semantic search limit changed. No external dependency or second truth store was added. Source corrections and learning corrections remain separate journaled operations.

### Reference factoring and continuity

An ambiguous clause previously required a Cartesian set of complete reference assignments before its recursive native construction could survive. M121 can instead retain one native tree with one native variable and `Domain` per exact source mention. Two mentions with nine candidates each are retained in one constructor attempt, with **zero joint assignments searched**. A singleton local domain is still not proof of a consistent complete assignment.

Candidates inherit native role requirements. Proven type conflicts are removed; unknown compatibility remains open. The complete tree retains cross-role constraints. Factored trees stay `scope_open`, expose `native_reference_deferred`, and cannot make `source_complete` true. If even native construction fails, unexpanded domains and unit-level exhaustion are reported explicitly.

These domains now feed the existing identity views, conditional role relevance, exact source spans, clarification targets, and learning needs. Historical possession can identify the same possessed object without asserting current possession. Unknown ownership branches remain alternatives. Independently grounded evidence remains answerable after both retained and failed reference constructions.

## Exact observed examples

### Dog: the first nominal and the nested action clause

The first source unit, beginning “A DOG once had a nice piece of meat for his dinner,” retains the described object and its unknown relations. It does not manufacture a category called `his dinner`, infer that the piece is the meat, or project separate possession of the meat.

The untouched nested clause beginning “As quick as thought he snapped…” now retains:

- The comparison prefix as an unresolved modifier with its original span.
- The unknown `snapped` action and its marked `at` operand.
- Contrast and the exact `in doing so` modifier, without misreading its `so` as a causal connector.
- Past unresolved HAVE + TO modality around opening a possessed mouth, rather than possession of an infinitive.
- Past downward motion of a possessed piece and the destination description containing `of the stream`.
- Four separately addressed reference domains, each retaining three possible source references, without selecting an assignment.

The motion query now permits its existing native spatial reading when the participant's type is unknown. Known nonspatial participants still reject that reading. A concrete destination such as `bottom of the stream` uses the same descriptive nominal constructor as other native operands; it creates no place witness or bottom-of relation.

The original “Where did the meat fall?” remains unknown. Its native query now exists, but the source's falling piece has not been identified with the meat. Likewise, `went home` does not supply an unlearned return-home relation.

### Rabbit: source ownership, morphology, and complete object collections

The attributed speaker survives the quote's temporal suffix as an opaque source-owned identity. Quote contents retain their scope. The later object collection retains both a loaf of brown bread and a counted group of five currant buns; the numeral no longer starts an accidental independent clause.

The separate learning intervention supplies exactly:

```text
Took is the past tense of take. Bought is the past tense of buy.
```

| Original question | Before declarations | After declarations and after database reopen | After declaration withdrawal |
|---|---|---|---|
| Did Mrs. Rabbit take a basket? | Unknown | Qualified partial description; basket membership, unknown distribution of take, actor description, and reference alternatives remain explicit | Unknown |
| What did Mrs. Rabbit buy? | Unknown | Complete source object collection as a conditional partial description; `identity_resolved=False` | Unknown |

The buy description retains all seven candidate antecedents for `She`. Its `matches_description=True` means that a conditional source interpretation matches the question; `support_verified=False`, `committed=False`, and `conditional_on_interpretation=True` remain explicit. Neither `take` nor `buy` receives an action meaning. The unchanged, untaught corpus score excludes this intervention.

### Spending: usable examples and retained native questions

“Can a gym membership be a want?” now returns the explicit source example with its `may` qualification and the unresolved comparison with query `can`. It remains `partial_description`, with `matches_description=None`. Bare universal classification is not introduced.

“Is rent an obligation?” remains unknown but now returns the relevant source description and the actual open dependencies: the meaning of `include` and the obligations/obligation form relation.

All three previously blocked broad Spending questions now retain native query structures. Matrix answer slots remain inside their marked argument rather than being appended to a `when` subordinate clause. Generic `you` comes from the source-owned functional construction, without identifying the actual reader. `Tracking monthly spending` stays a pending nominal at its explicit finite boundary; tracking is not equated with knowing. `On time` is retained as a nonspatial unresolved qualification rather than a location.

All three answers still remain unknown. The rhetorical source fragment has no native graph, and “Try cutting back…” still lacks directive/control semantics; its current provisional actor originates from `Try`. Query construction alone does not supply that missing source relation.

### NOAA: an answer without resolving the entire description

The exact question “What does the radiosonde measure?” now returns pressure, temperature, and the pending `relative humidity` nominal. It retains both the generic governor and the source's while-carried-aloft condition. Strict proof remains unknown; the conversational result is a qualified source description.

The frozen literal grader labels this answer correct because the requested list is present. Its evidence band is **partial_matching**, not verified support. Unknown `relative` is no longer invented as the bearer of a humidity property.

## Validation and unchanged-corpus measurements

| Evaluation | M120 | M121 |
|---|---:|---:|
| Original external positive questions, 25 | 9 correct, 3 partial, 12 missed, 1 incorrect | 9 correct, 4 partial, 11 missed, 1 incorrect |
| Original external proof-verified supported answers | 6 | 6 |
| Original source units retaining a native graph, 42 | 23 | 27 |
| Original unsupported controls, 10 | 0 positive readouts | 0 positive readouts |
| Existing M119 authored questions, 56 | 26 verified positives, 2 partial positives, 7 misses, 21 appropriate uncertainties | Unchanged |
| Existing M120 authored positive questions, 20 | 15 verified, 4 probable, 1 partial | Unchanged |
| Existing M120 authored unsupported controls, 13 | 0 positive readouts | 0 positive readouts |
| Existing source lifecycle, 8 questions | 4 verified positives, 4 appropriate uncertainties | Unchanged |
| Additional natural diagnostic positives, 6 | 6 missed | 1 conditional partial answer, 5 missed |
| Additional natural source units retaining a native graph, 11 | 3 | 5 |

The EPA/NOAA/NIST excerpts form a small previously selected diagnostic, not a random or blind population sample. All original source text, questions, schedules, and grading helpers were preserved. The baseline runtime hashes match the exact M120 archive and its recorded evaluations. The existing incorrect literal-grade answer remains visible in the comparison.

The legacy, authored, transfer, and lifecycle replay includes **50 unsupported controls with no positive readouts**. Fifteen still report an open English query meaning, so those abstentions provide weaker scope evidence. The three additional natural controls also remain query-open.

Stronger targeted checks include six existing manually constructed native scope controls, all with retained focal source graphs, and four new native negative/modal/conditional/quoted readout controls, also all with real source graphs. Each remains unasserted; the six-control audit preserves three independent verified positives. The independent reference audit passes all 14 checks covering role filtering, unresolved joint consistency, query purity, persistence, correction, and withdrawal.

The full suite ran **350 tests in 195.913 seconds**. Runtime and test hashes were unchanged throughout. All existing test files are unchanged. Forty-five new tests cover the implemented behavior and its relevant negative cases.

### Trace fidelity and performance

The saved diagnostic contains **133 original-corpus traces and 35 additional natural traces**, including source processing, actual native graph-completion calls, and strict question decoding. None was truncated. Successful speculative constructor events are recorded separately from retained roots; neither is proof of a proposition outside its source scope.

The observer audit compares all eight cases with tracing on and off in isolated readers sharing an explicit source namespace. Source graphs, learning needs, answers, and complete semantic receipts are equal. Ordinary transient reads keep their native distinct UUIDs. Questions preserve source alternatives, working and durable identities, claims, history, events, and engine revision in the targeted purity audit.

Observed original-corpus ingestion increased from **7.783 to 12.637 seconds**; all measured question routes increased from **16.074 to 17.723 seconds**. Rabbit ingestion increased from **2.004 to 4.783 seconds** as its previously lost structures and reference alternatives became available. These are single-run observations using the recorded M120 baseline, not a controlled throughput study. This release has an ingestion cost; no performance gain is claimed.

## Concrete remaining bottlenecks

1. **Unexpanded source constructions:** original Dog units 5, 9, and 11 retain explicit failures `unknown_action:he`, `missing_operand`, and `unknown_action:trying`, with their unexpanded reference domains. Unit numbers are zero-based.
2. **Missing semantic relations:** piece/meat correspondence, OF/FOR senses, snapped interaction meaning, mother/Mrs. Rabbit identity, include/category membership, and knowing/tracking/prioritizing relationships remain open.
3. **Source force and control:** the Spending rhetorical fragment and Try + gerund construction still block the relevant source meaning and deictic continuation.
4. **Dense exposition:** EPA purpose/ellipsis queries and NIST's long nominal/coordination structures still fail. Five of six additional natural positive probes remain missed.
5. **Factored readout:** factored trees support inspection, relevance, learning targets, and clarification. Current partial-answer readout conservatively skips their `scope_open` roots; query-local matching over those domains remains incomplete. Domain factoring does not establish joint satisfiability.
6. **Scope and paraphrase acquisition:** retained source structure and candidate interaction constraints do not themselves license new lexical aliases, event execution, or stronger paraphrases.

## Reproduction and evidence

Use Python 3.12 from the extracted project root:

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
PYTHONPATH=. python evaluation/run_m120.py evaluation/replayed_legacy.json --suite legacy
PYTHONPATH=. python evaluation/run_m120.py evaluation/replayed_authored.json --suite fresh
PYTHONPATH=. python evaluation/run_m121.py evaluation/replayed_natural.json --suite natural
PYTHONPATH=. python evaluation/intervention_m121.py evaluation/replayed_rabbit_forms.json
PYTHONPATH=. python evaluation/audit_reference121.py evaluation/replayed_reference_audit.json
PYTHONPATH=. python evaluation/audit_meaning121.py evaluation/replayed_meaning_audit.json
PYTHONPATH=. python evaluation/run_m121.py evaluation/replayed_traces.json --suite original --traces
```

Key evidence included in the archive:

- [Full test receipt](evaluation/tests_m121_receipt.json) and [log](evaluation/tests_m121.log).
- [Original/legacy comparison](evaluation/prose121_legacy_comparison.json), [authored/lifecycle comparison](evaluation/prose121_fresh_comparison.json), and [natural comparison](evaluation/natural121_comparison.json).
- [Rabbit form-learning lifecycle](evaluation/rabbit_forms121.json), [reference audit](evaluation/audit_reference121.json), and [readout/acquisition audit](evaluation/audit_meaning121.json).
- [Original nucleus traces](evaluation/external121_nucleus_traces.json), [natural nucleus traces](evaluation/natural121_nucleus_traces.json), and [observer equivalence](evaluation/observer121_check.json).
- [Source/query breakdown](evaluation/bottlenecks121.json), including exact before/after native roots, source spans, dependencies, query terms, observed failures, and pointers into the full traces. Source and query evidence in each revised case use the same reader's identity namespace.
- `RELEASE_M121.json`, `evaluation/prose121_freeze.json`, and `evaluation/patch_check_m121.json` for source provenance, runtime hashes, and exact-base patch verification.

The patch contains implementation, tests, replay tools, and documentation. The complete archive additionally contains the measured raw receipts and earlier project history. No retired exact-output or comprehension-score release gate has been reinstated.
