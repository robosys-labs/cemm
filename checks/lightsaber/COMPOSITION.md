# Lightsaber · Recursive clauses and interacting events

**The reader can compose learned clauses and execute dependent events within its grounded vocabulary. It answered zero of 504 questions on three pre-existing prose panels.** These experiments leave broad ordinary-prose comprehension unproved.

## What was frozen

The [protocol](composition/protocol.json) pins the previous three paired seed frames and the exact two earlier 32-word teaching documents at [93ff4df](https://github.com/robosys-labs/cemm/commit/93ff4df21485dfd421ea90086ece9a01e8071248). No new teaching was supplied for any prose result. The runtime only received the seed, the document strings, two source identities and the passage plus the question. A separate opaque test language exercises mechanics. Its lessons never enter a prose run.

The [protocol commit](https://github.com/robosys-labs/cemm/commit/f07aa7dffd668ba90ed41ccf642cf78794a6e937) preceded implementation. [Initial code](https://github.com/robosys-labs/cemm/commit/ba6e5583285b376634cef8e38c793df11f1ca445) preceded the [first 20 questions](https://github.com/robosys-labs/cemm/commit/cc556247f944313a0857431e4138cfddd071fdf8). [First results](https://github.com/robosys-labs/cemm/commit/a1670d90bb3012ed6d63ad2a9e5c04f3e1eeabdf) preceded [two subsequent fixes](https://github.com/robosys-labs/cemm/commit/03b207cf881129b3f9a3688d26e8c433e3cc25b8). A [separate confirmation set](https://github.com/robosys-labs/cemm/commit/9bd840fa64278d32f8c9c0cd7cb0b5599cdd7af8) was then written and sealed before inference. The implementer wrote both new sets with knowledge of the available vocabulary. This limits what those scores can establish. Related interventions are not independent samples.

## Measured results

Exact answers use case folding and whitespace normalization only. An estimate with an open dependency earns no answer credit. The denominator includes questions without an interpretation. Questions marked unknown are counted separately and remain in the total.

| Reader and set | Total | Answerable | Exact | Wrong | Answerable left open | Unknown withheld |
|---|---:|---:|---:|---:|---:|---:|
| Previous reader, first set | 20 | 17 | 0 | 0 | 17 | 3 |
| Initial implementation, first encounter | 20 | 17 | 8 | 0 | 9 | 3 |
| Final implementation, same inspected set | 20 | 17 | 11 | 0 | 6 | 3 |
| Previous reader, confirmation | 10 | 9 | 0 | 0 | 9 | 1 |
| Final implementation, confirmation | 10 | 9 | 6 | 0 | 3 | 1 |
| Ordinary A6 | 64 | 62 | 0 | 0 | 62 | 2 |
| Prose holdout v1 | 200 | 160 | 0 | 0 | 160 | 40 |
| MC160 open | 240 | 240 | 0 | 0 | 240 | 0 |

Results for the three pre-existing panels were identical across all three versions. Among 1,261 passage units from 116 stories, the reader aligned seven facts and found zero learned event sites. One of 504 questions mapped to a field. None produced an answer candidate. The first measurable bottleneck was vocabulary and frame coverage, before the temporal solver. No-answer precision is undefined. These panels supply no positive evidence for the new mechanisms.

[First questions](composition/fresh.json) · [Baseline](composition/baseline.json) · [First run](composition/first.json) · [Inspected replay](composition/result.json) · [Confirmation questions](composition/confirmation.json) · [Confirmation baseline](composition/confirmation_baseline.json) · [Confirmation results](composition/confirmation_result.json)

## Two source traces

The confirmation passage below has two embedded relations and two transfers. The reader never saw the test names, object or chain as a teaching example. Offsets are zero-based character intervals excluding the end. The evidence graph is at revision 3.

> The street went dark. Dara noticed the lantern that the man that Imani noticed was carrying. The man passed the lantern over to Eva. Eva passed the lantern over to Malik.
>
> Who carried the lantern?

| Span | Interpreted relation or effect |
|---|---|
| 22–91 | Dara noticed the lantern |
| 35–91 | The man carried the lantern |
| 52–78 | Imani noticed the man |
| 93–131 | The man transferred the lantern to Eva |
| 133–169 | Eva transferred the lantern to Malik |

**Malik** ranks first at 0.9048. Eva and the man each retain 0.0476. Reversing the recipients in the paired passage returns **Eva**. This alone could reward picking the last person. The next pair tests that explanation.

> The pencils were still on the floor. Farah handed the sketch that Chioma owns to Anton. Anton handed the sketch to Beth.
>
> Who owns the sketch?

The nested span at 50–77 supplies Chioma as owner. At 37–86 and 88–119 the most supported program reads the previous owner. **Chioma** ranks first at 0.9333. Anton and Beth each retain 0.0333. Changing only the embedded owner to Beth changes the result to Beth. These are uncalibrated weights under the existing noise setting of 0.1.

The three confirmation misses are retained in the records. The harbour reading reconstructed the ferry owner, then treated an unrelated observation as possible interference. The parcel reading lacks a learned effect for the requested field. The plate question has no usable question frame. A later unknown action or a paraphrase can still defeat the reader.

## Native execution

- [Span chart](https://github.com/robosys-labs/cemm/blob/03b207cf881129b3f9a3688d26e8c433e3cc25b8/cemm_lightsaber/engine.py#L99-L280) combines smaller captured spans in order of length. A join learned from an embedded example can be reused with another witnessed relation. The score counts covered literal positions and favors direct evidence on a tie. Equal competing readings retain shared facts at matching source paths. Nested operands work in either role, inside events and in questions. Question constraints are checked against the source. Unobserved connectors, arbitrary conjunction, quotation, negation and free syntax remain outside the demonstrated fragment.
- [Event composition](https://github.com/robosys-labs/cemm/blob/03b207cf881129b3f9a3688d26e8c433e3cc25b8/cemm_lightsaber/sequence.py) walks backward from a requested field through the objects touched by earlier operations. It builds a new state variable per target per occurrence. Each distinct construction has one latent program with its existing family factors. Repeated executions use that same variable. The solver propagates alternative values through the sequence without committing intermediate winners. Explicit observations can reset one input. Unknown relevant operations remain open. This composes the existing single-write programs within one relation, including reads between objects. It does not infer arbitrary cross-field causality.
- [Atomic controls](contract_composition.py) check depth, both operands, conflicting attachments, limited work, nested question obligations, 40 events, earlier writes read by later copy operations, later independent changes, retraction and forged replay. Direct enumeration over five histories agrees with solver marginals to 12 decimal places. In the copy control, writing M to X before copying X into Y yields M in Y even after X becomes T. Copying before that write yields P in Y.
- One earlier test explicitly required two recognized events to remain unresolved. It now checks that both execute, the owner and weights survive and withdrawal reopens the reading. Unknown interventions still have to block unsupported selection. Previously recorded single-event results are retained with updated code hashes and nested addresses. After the first evaluation, two fixes scoped earlier gaps to the lifetime of the observed field and allowed a witnessed multiword participant to reappear with different capitalization. Folded spelling alone cannot redirect a write to another object.

## Reproduction

[Regression evidence](composition/regression.json) pins code snapshots, hashes, old and new suite counts and run times. All 100 current Lightsaber contracts and all 780 legacy tests passed. Native order and noise checks passed 1,440 combinations. All 168 earlier controlled item records matched byte for byte. The separate legacy harness still scored role recall 123/123, EM 0.0417 and F1 0.0547 on its respective panels. Those figures describe Sapiens. They say nothing about Lightsaber accuracy on SQuAD.

From the checkout root, use Python with assertions enabled. [The earlier run instructions](DISCOURSE.md) include the legacy discovery, experiment and funnel commands.

```sh
export PYTHONHASHSEED=42
python3 -B -m unittest discover -v -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.composition_eval --verify
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.discourse --verify
python3 -B -m checks.lightsaber.contract_transfer
```

To compare runtime revisions, run the final [evaluation script](composition_eval.py) by absolute path with the chosen separate checkout as the sole entry in PYTHONPATH. Use no arguments for the first set plus all existing panels and `--confirm` for the confirmation set. The scorer checks the hashes of the lessons and panels, independently replays validation and verifies that asking questions never mutates the journal.
