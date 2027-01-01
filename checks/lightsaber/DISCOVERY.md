# Lightsaber · discovery from a single passage

**Two exact answers in 504 independent questions from an empty reader.** Both used a relation and an operand already expressed in the passage. Disabling learned correspondences and within-passage event updates changed zero answers. Transfer works in the isolated controls. It has yet to produce a correct independent answer.

## Independent test

[The pinned protocol](composition/protocol.json) fixes all three inputs, the noise model, work budget and exact scoring. In the [empty run](discovery/cold.json) the reader receives just the source and question. No seed, examples, answer choices, feedback or cross-story memory enter the reader. A second [audit](discovery/audit.json) recreates a fresh reader for every question, validates its evidence, checks the journal and compares each answer with transfer disabled. Source-only ingestion and journal replay run on separate readers that never see questions.

| Panel | All | Determinate | Any candidate | Answered | Exact | Wrong |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary A6 | 64 | 62 | 3 | 0 | 0 | 0 |
| Prose holdout | 200 | 160 | 19 | 0 | 0 | 0 |
| MC160 open | 240 | 240 | 70 | 3 | 2 | 1 |
| Total | 504 | 462 | 92 | 3 | 2 | 1 |

The reader left 459 determinate questions open and withheld all 42 questions marked unknown. Precision was 2/3 on three answers. Of the remaining 89 questions with candidates, 82 had a unique conditional estimate. Only one matched the reference. Seven retained ties. Across all 462 determinate questions the correct string appeared anywhere in the candidate set just three times. Ranking alone cannot close this gap.

The two exact answers were “our neighbors” and “Jim”. The error returned “It” for a fishing pole. The full source evidence was available to replay the mistaken reading. A replay validates lineage and execution, never the correctness of a choice of referent.

[Historical exposure](discovery/replay.json) kept the previous seed and both documents unchanged. It answered two, both exact. The prior revision answered zero with either exposure. The previously published [20-item results](composition/result.json) and [10-item confirmation](composition/confirmation_result.json) still match, including their traces.

The panels are independent of the teaching documents. They are repeated diagnostics. Outputs were inspected during development, so these scores cannot be treated as a new blind test. The [first development run](discovery/regression.json) with historical exposure answered eight, three exact. Later checks for unresolved references, boundaries, embedded operands and possible intervening events withheld five wrong answers and one correct answer. The latter described an animal collecting food. A later co-mention kept the answer conditional. No panel, teaching text, label or scoring criterion was changed.

## Where acquisition stalled

Before the questions, 116 independent stories yielded 1,680 addressed windows and 49,686 possible binary splits. In 2,656 within-story cue groups both endpoint columns varied. These counts include many incompatible segmentations. Zero groups supported a reusable equivalence, reversal or two-edge equation under the current contrast policy.

A first pass that required known alternative participants proposed no events. Allowing first mentions produced 3,505 competing event sites across 42 stories. These are alternative cuts, often of the same occurrence. Only one later fragment matched a proposed field and key. It did not distinguish an update. All 116 isolated journals replayed with **zero learned event contrasts**. This is the principal measured limit of the event mechanism. Hypotheses about the cause include unstable constituent boundaries, missing discourse identity and outcomes expressed indirectly. The counts do not separate those causes.

## What the atomic controls establish

- [Induction](../../cemm_lightsaber/induction.py) enumerates contiguous cue intervals between two addressed operands. It compares observed pairs in both orientations and composes two occurrences through an identical middle operand. A second varying pair must reproduce an alignment. Copies cannot supply it. An overlapping contradiction removes it. The policy assumes recurrence and stable spans. It has no word list, language-specific predicate mapping or benchmark-specific grammar.
- [The reader](../../cemm_lightsaber/engine.py) creates event candidates and runs the existing typed program search before consuming later observations. A known pair can reappear with a new participant. Each possible first mention masks one residual token while keeping the other positions fixed. Exhausted comparisons remain incomplete for the affected field.
- [The learning loop](../../cemm_lightsaber/learning.py) uses an independently read outcome. Multiple compatible argument cuts prevent attribution. Local updates require an earlier disjoint target. They reuse the family-normalized program factors and never enter the question journal. Stored observations can be corrected, replayed or withdrawn. Unchanged observed outcomes can leave reading prior state and copying a participant equally probable. The two-event control preserves that tie.
- [Projection](../../cemm_lightsaber/facade.py) binds the requested field in the existing sequence solver. [Validation](../../cemm_lightsaber/validation.py) rebuilds passage evidence from the original request at the pinned revision. Missing constraints, ambiguous identities and unfinished work stay visible. Weights are uncalibrated. Explicitly scoped exposures are excluded from learning. General recognition of reported speech, negation and arbitrary syntax in raw text remains open.

[Seventeen discovery tests](contract_discovery.py) include opaque symbol substitutions, reversed relations, missing links, counterexamples, first mentions, duplicate observations, temporal order, uninformative outcomes, incomplete search, correction, withdrawal and forged evidence. [Three authored illustrations](discovery/illustrations.json) make the operations readable. They are controlled examples, excluded from both independent panels and teaching. With transfer enabled they return Sam, Hana and Kate. With transfer disabled all three stay open.

## Verification

[Regression evidence](discovery/regression.json) records runtime and input hashes, suite counts, the intermediate mistakes and the paired results. All 117 Lightsaber contracts and 780 legacy tests passed. The 168 prior controlled records were byte-identical. The separate legacy Sapiens harness was unchanged at 123/123 roles, EM 0.0417 and F1 0.0547 on its respective samples.

Run from the repository root with assertions enabled. The [previous instructions](DISCOURSE.md) include the independent arithmetic, solver and evaluation commands.

```sh
export PYTHONHASHSEED=42
python3 -B -m unittest discover -s checks/lightsaber -t . -p 'contract_*.py'
python3 -B -m checks.lightsaber.composition_eval --verify
python3 -B -m checks.lightsaber.discovery_eval --verify
python3 -B -m checks.lightsaber.verify_development
python3 -B -m checks.lightsaber.discourse --verify
python3 -B -m checks.lightsaber.contract_transfer
for suite in checks tests acceptance
do
  python3 -B -m unittest discover -v -s "$suite" || exit 1
done
```

Use `python3 -B -m checks.lightsaber.composition_eval --cold` for the 504 empty-reader records. Use the same script by absolute path with the baseline checkout on PYTHONPATH to reproduce the prior scores. The audit includes the zero-based panel position, question digest, ranks, offsets, gaps and evidence roots for every cold candidate.
