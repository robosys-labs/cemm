# Lightsaber · Paragraph reading and resumable learning

**The reader transferred all 24 intended effects in this developer-authored comparison and made no assertions on 24 foils.** The same author implemented the reader and wrote the lessons. These results measure the behavior of the engineering controls. The independently authored Plan 1B pilot remains open.

## Revisions and comparison

- [d91d204](https://github.com/robosys-labs/cemm/commit/d91d204ec63af300c1c66b0b43e1c3f757510138) fixed the inputs, labels, controls and scorer before the reader changes. The [protocol](development/protocol.json) records lengths, treatment order, budgets and hashes.
- [1ef6aea](https://github.com/robosys-labs/cemm/commit/1ef6aea6d40bb012ef3e1b4e0e1f53a07bdb5cc8) ran the first comparison. The [execution record](development/execution.json) pins the implementation tree and constructor registry.
- [dee9b00](https://github.com/robosys-labs/cemm/commit/dee9b008485dd460ac5c6eb271e38692a7d04aa4) added partial-state execution and reversible paired descriptions.
- [f228032](https://github.com/robosys-labs/cemm/commit/f228032488090e68a2b647cfc03f1550bbe3a244) removed redundant analysis. The final 168 item records matched the first run byte for byte before compaction. [Item evidence](development/items.json) stores the same JSON values, including errors, missing paths, alternatives and sources.

### Raw text, no inquiry

Each of the [12 scenarios](development/lessons.json) starts a new reader with four paired descriptions. Each uses its own unfamiliar construction, two possible argument projections and a prior-state read. Names, targets and question answers change between the two documents and the probe. The receiver, argument order, preserved field and wording vary. The documents are controlled paragraphs. No example provides a program, operation mapping, target role label or reference answer to the reader at evaluation. Per-exposure noise is zero and priors are uniform. All model scores remain uncalibrated.

Every control has the same seed. The frozen reader ingests the same text with learning disabled. Shuffling swaps the outcome and a distractor outcome on a different object while retaining the token multiset and length. The first foil uses an ambiguous second observation. The second asks about an absent object. The same 12 scenarios appear in each comparison.

| Probe | Treatment | Control | Wins | Ties | Losses |
|---|---|---|---:|---:|---:|
| First field | One document | Frozen | 12 | 0 | 0 |
| First field | One document | Shuffled | 12 | 0 | 0 |
| Second field | Both documents | First only | 12 | 0 | 0 |
| Second field | Both documents | Frozen | 12 | 0 | 0 |
| Second field | Both documents | Shuffled | 12 | 0 | 0 |

| Exposure | Questions | Answered | Grounded | Grounded and correct | Precision among grounded |
|---|---:|---:|---:|---:|---:|
| One document, both questions | 24 | 12 | 12 | 12 | 100% |
| Both documents | 24 | 24 | 24 | 24 | 100% |
| Both documents, frozen | 24 | 0 | 0 | 0 | undefined |
| Both documents, shuffled | 24 | 24 | 24 | 0 | 0% |

The [scorer](pilot.py) checks a fresh journal replay, the requested role, the annotated pre-state and operands, source identity and span, ancestry, candidate coverage and an independent evaluation of the selected slot. Wrong lessons can still produce well-supported wrong answers. The finite controls share the same write language. Perfect scores here give no general accuracy estimate.

## Behavior and limits

**Revisions and budget.** The first bounded page retains its original revision, constructor manifest, digest, source address, operands, outputs and next offset. `reader.pending()` lists active source IDs. Each `reader.resume()` advances one page of the oldest waiting search. Pass a root to select a source. Publication uses one graph transaction. A superseded or withdrawn job cannot contribute. A completed retrospective explanation can teach a mapping but cannot earn a successful prediction trial. Ordinary ingestion and read-only inspection never advance search implicitly. Ambiguous attachments and unexplained labels remain unresolved.

**Queries.** The question and fixed participant stay on the request. A participant mentioned in the current scene can constrain a yes/no question. An unrecognized query argument is still treated as an open slot, so arbitrary unseen names and interrogatives are not yet reliably distinguished. The reader uses punctuation and newlines as structural boundaries. It can skip an unrelated gap and preserve uncertainty on repeated touches of the same field. Nested scopes, abbreviations, multiple interacting events and general clause decomposition are outstanding. Explicit force must still be supplied for hypothetical or denied teaching episodes.

**Partial state.** A learned write can project a visible argument even if the prior value was never mentioned. A missing prior read remains unresolved. The reader can reuse a witnessed alignment in a fresh statement or question. The first parallel-description experiment requires two clauses with a unique shared key and participant. It learns a reversible correspondence under a shared-scene assumption. Broader polysemy and independent-cause alternatives are untested.

### Unchanged ordinary prose

[Diagnostic records](development/diagnostics.json) include revisions, ranks, spans, open dependencies, source roots and hashes of the relevant functions. See the pinned [reader](https://github.com/robosys-labs/cemm/blob/f228032488090e68a2b647cfc03f1550bbe3a244/cemm_lightsaber/facade.py), [alignment](https://github.com/robosys-labs/cemm/blob/f228032488090e68a2b647cfc03f1550bbe3a244/cemm_lightsaber/engine.py) and [learning loop](https://github.com/robosys-labs/cemm/blob/f228032488090e68a2b647cfc03f1550bbe3a244/cemm_lightsaber/learning.py).

1. At revision 3, the first observed description absorbs a relative clause into the object span. The learned operation yields Sam as a conditional estimate. The reference linking the later pronoun to that object remains open. No answer is asserted.
2. At revision 3, the second question has no aligned relation. After one [extra paired description](development/parallel.json), revision 4 recovers Kofi as the earlier owner. The intervening event has no known effect on ownership, so the current answer is still open. On two fresh controls without that event, the reader returns Kofi in both question directions. Withdrawal at revision 5 restores the original gaps. The extra lesson is excluded from the two-document comparison.

Neither ordinary question counts as a grounded success. `result.estimate` exposes a conditional candidate and `result.best` withholds selection on a tie or an unresolved required path. The validation view is reproducible at the original revision.

## Verification

The final run passed all 72 Lightsaber tests and 780 existing tests (439 checks, 283 tests, 58 acceptance). The 1,440 opaque-name, order and noise trials also passed. The legacy 240-question SQuAD stages were unchanged, with EM 0.0417 and F1 0.0547. Role recall on the separate legacy panel remained 123/123. These measures do not evaluate Lightsaber on SQuAD.

[Regression evidence](development/runs.json) includes the legacy suite digests, tests and arithmetic controls. The separate Sapiens harness uses the same frozen sample before and after. Its numbers are a legacy regression check only. Run the commands below on a fresh Git checkout, then use the three legacy discovery commands in [the first results](RESULTS.md).

```sh
export PYTHONHASHSEED=42
python3 -B -m checks.lightsaber.run 1b
python3 -B -m unittest -v checks.lightsaber.contract_atomic checks.lightsaber.contract_frontier checks.lightsaber.contract_transfer checks.lightsaber.contract_continuation
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.contract_transfer
python3 -B evaluation/funnel.py
```

The raw transfer probe now takes two analyses, one to answer and one for independent validation. In two 200-query runs after 20 warm-ups, the original two-document holder question took median 1.03 and 1.27 ms after reuse, compared with 2.64 and 2.82 ms before reuse. Concurrent test load varied. These timings describe this short fixture only.
