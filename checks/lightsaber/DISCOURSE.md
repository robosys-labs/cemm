# Lightsaber · Learning a clause, a reference and an event effect

**Both unchanged questions have supported answers after two 32-word teaching passages.** The earlier reader answered neither question with the same new passages. With the original lessons alone both readers still abstain. This is a development result on two inspected questions. It does not measure accuracy on unseen prose.

The [original probes and three seed frames](additional.json) are unchanged. The [two teaching texts](development/discourse.json) use different participants and objects from the probes. They contain six and seven sentences, including deliberate restatements and before/after observations. These are author-designed contrasts. The reader gets the three existing paired seed frames, raw text and two source identities. It receives no pronoun inventory, clause boundaries inside a sentence, event code, invariant about ownership or expected probe answers.

| Input to a fresh reader | Carrier after event | Owner after event |
|---|---|---|
| Previous implementation, new pair | Open identity, Sam estimated | Unaligned |
| Current implementation, original lessons | Open identity, Sam estimated | Unaligned |
| Current implementation, new left only | Open identity, Sam estimated | Unaligned |
| Current implementation, new right only | No supported answer | Open event, Kofi estimated |
| Current implementation, new pair with learning off | No supported answer | Unaligned |
| Current implementation, new pair | **Sam** | **Kofi** |

## What changed at the source spans

The [earlier diagnostic](https://github.com/robosys-labs/cemm/blob/b4d6b6bb5e045755cc88b59c08a36113018ff809/checks/lightsaber/development/diagnostics.json) showed the first object absorbing the embedded material. The second question lacked an aligned relation. Adding a parallel description recovered only an earlier owner. The [replay trace](development/discourse_trace.json) preserves both causal controls and the current addresses, ranks, source dependencies and code hashes. Offsets below count characters from zero, excluding the end. Both readings are at graph revision 3.

### Who carried the fruit?

> Sam noticed the fruit that Tola was carrying. It belonged to Kofi. Tola passed it over to Sam.

| Overlay span | Reconstructed binding | Evidence |
|---|---|---|
| 0–44 | Sam noticed the fruit | Outer seed relation and shared object |
| 12–44 | Tola carried the fruit | Embedded relation learned from source 0 |
| 46–48 and 79–81 | Both mentions point to the fruit at 12–21 | Substitutions in sources 0 and 1 |
| 46–65 | The fruit belonged to Kofi | Seed relation with the resolved key |
| 67–93 | Tola and Sam occupy the two argument slots | Source 0 outcome at 160–183 favors writing argument 1 |

Before the event, the answer is Tola. After it, the model assigns Sam 0.9048 and Tola 0.0952. Two programs yield Tola, so their mass is combined. Exchanging the direction of the event changes the answer to Tola. Removing the embedded example leaves the original identity gap.

### Who owns the fruit?

> Kofi owns the fruit. Tola handed it to Sam.

| Overlay span | Reconstructed binding | Evidence |
|---|---|---|
| 0–19 | The fruit belonged to Kofi | Paired description from source 1 |
| 33–35 | The mention points to the fruit at 10–19 | Substitutions in sources 0 and 1 |
| 21–42 | Evaluate two possible writes and a prior-state read | Source 1 outcome at 145–171 favors the read |

Kofi receives 0.9333, Sam and Tola 0.0333 each. The teaching outcome is the discriminating evidence. Deleting it leaves the event open. Changing only that outcome to the recipient makes the answer Sam. Equally weighted conflicting sources leave a tie. A later explicit owner supersedes a prediction. Scores use the original noise setting of 0.1 and remain uncalibrated.

## Implementation and limits

- [Learning](https://github.com/robosys-labs/cemm/blob/3ece6ba74e07d6d51bb931c9114374b99627e9fd/cemm_lightsaber/learning.py#L246-L296) aligns a grounded neighbor inside a captured operand and abstracts the two slots. The result transfers to another enclosing predicate. A parallel restatement that varies one slot contributes a substitution hypothesis. Only literal observations can supply labels.
- [Live reference index](https://github.com/robosys-labs/cemm/blob/3ece6ba74e07d6d51bb931c9114374b99627e9fd/cemm_lightsaber/memory.py#L47-L55) requires variation in both referents and counterpart values. Repeating one pairing cannot establish reuse. [The reader](https://github.com/robosys-labs/cemm/blob/3ece6ba74e07d6d51bb931c9114374b99627e9fd/cemm_lightsaber/engine.py#L84-L113) keeps possible antecedents in their native roles. With two compatible objects it withholds selection. It never edits the question text.
- [Event execution](https://github.com/robosys-labs/cemm/blob/3ece6ba74e07d6d51bb931c9114374b99627e9fd/cemm_lightsaber/facade.py#L136-L191) uses the existing program posterior. Interpretation witnesses accompany the result without adding likelihood votes. [Validation](https://github.com/robosys-labs/cemm/blob/3ece6ba74e07d6d51bb931c9114374b99627e9fd/cemm_lightsaber/validation.py#L99-L122) reconstructs the original request, facts, links and event at the pinned revision. A missing link invalidates a supplied trace. Retraction restores the previous live indexes and the historical journal replays independently.
- This supports a single embedded binary relation and a learned single-write event. Adjacent restatements are an assumption and can be coincidental. Multiple compatible antecedents, rival decompositions, unknown interventions and repeated changes to one field remain open. The reader still lacks general recursive clause analysis, discourse salience ranking and joint execution of arbitrary event chains. The independent Plan 1B evaluation remains open.

## Reproduction

[Initial tests and teaching documents](https://github.com/robosys-labs/cemm/commit/9467f4743b298970adf152700542fc343f22934c) preceded the [implementation and additional controls](https://github.com/robosys-labs/cemm/commit/3ece6ba74e07d6d51bb931c9114374b99627e9fd). The [run record](development/discourse_runs.json) includes the old implementation on the new inputs, per-suite digests and legacy results. The [previous comparison](DEVELOPMENT.md) retained all 168 item records. Its diagnostic now displays learned descriptions as aligned facts. Its answers, estimates and dependencies stayed unchanged.

All 87 Lightsaber tests passed, including 15 discourse tests. All 780 legacy checks passed with the same names and outcomes. All 1,440 native order/noise trials and 48 exchanges of names, document order and noise passed. These interventions reuse the inspected probes. The separate legacy role panel remained 123/123. The 240-question legacy funnel retained EM 0.0417 and F1 0.0547. Both legacy JSON results matched byte for byte.

Run in a fresh checkout. The last two commands use the same SQuAD data as the [previous comparison](DEVELOPMENT.md).

```sh
export PYTHONHASHSEED=42
python3 -B -m checks.lightsaber.run 1b
python3 -B -m unittest -v checks.lightsaber.contract_atomic checks.lightsaber.contract_frontier checks.lightsaber.contract_transfer checks.lightsaber.contract_continuation checks.lightsaber.contract_discourse
python3 -B -m checks.lightsaber.discourse --verify
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.contract_transfer
for e in arithmetic frontier one_two scoring; do python3 -B "checks/lightsaber/experiments/$e.py"; done
for s in checks tests acceptance; do python3 -B -m unittest discover -v -s "$s"; done
python3 -B evaluation/funnel.py --roles --out /tmp/roles.json
python3 -B evaluation/funnel.py --n 240 --out /tmp/funnel.json
```
