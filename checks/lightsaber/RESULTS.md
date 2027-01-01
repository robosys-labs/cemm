# Lightsaber development results

[Latest paragraph, continuation and transfer results](DEVELOPMENT.md) include the current verification commands. Earlier milestone results follow.

**Plan 1A passed. Native discovery and the first controlled learning cycle work. The independent Plan 1B pilot remains open.** All effects are local projections. No interpretation changes status permanently. No execution interface is enabled.

## What changed after the first checkpoint

| Revision | Evidence |
|---|---|
| [cb05fa9](https://github.com/robosys-labs/cemm/commit/cb05fa9ab983f255c36461764c475c6ee9761b3c) | [Foundation checkpoint](FOUNDATION.md) on the pinned tests-first branch. |
| [bd3119f](https://github.com/robosys-labs/cemm/commit/bd3119f4410cdfe46957874635f4d3d053d33357) | Native finite search passed the pre-feedback frontier, cursor, version, opaque renaming, omission and order controls before learning integration. |
| [8900a9b](https://github.com/robosys-labs/cemm/commit/8900a9b455eeb9ac311f0dd48eb32b3d463641ec) | Repaired a missing-dependency defect found during integration. Repeated the 1A gate with an additional case. |
| [8d18f7a](https://github.com/robosys-labs/cemm/commit/8d18f7a9af9c63bf01c0ca82825da5de73b82617) | Reversible learning, credit, self-model and validated facade. Final production tree for these results. |

[Recorded results](runs.json) include separate runs for the clean legacy baseline, first foundation (A), repaired foundation (A2) and integrated implementation (B). Each legacy suite digest covers the ordered lines beginning with `test_` in verbose unittest output, including a final newline. Exit codes, counts and every successful outcome were also checked. The tests were run concurrently, so durations measure wall time under load. See [foundation environment and checksums](FOUNDATION.md).

## What the reader discovered

The seed consists of three paired descriptions of scenes. It contains no mapping for the unknown operation. The reader matches scene participants to spans, abstracts their positions and records the remaining cues. Search enumerates a typed write from a participant or a previous state read to each possible target. The learning module freezes predictions for all visible fields at the gap, before processing later lines. It records one contrast per informative observed field. The graph owns observations and support. Transfer reads program weights and the new participants. The model has no program branch keyed to any of the fixture words.

In the separate two-target test there were eight programs, including two self-reads. Three agreed with the first observation. A discriminating second observation left one and removal reopened three. A three-program first page and resumed search recovered the full frontier. This is a bounded expression language with a fixed constructor registry. It assumes the available primitive operations and uses seed data to infer the surface mappings.

### Fresh participants, noiseless control

The probes append a question to the unchanged fresh prefix. D1 and D2 are different documents. ALT, D2 and REVERSED are successive versions of the second document.

| Active exposure | Predicted holder | Predicted owner | Relevant support |
|---|---|---|---|
| Seed only | open | open | none |
| D1 | Ali | open | D1 on holder only |
| D1 and ALT | Ali | unresolved, Jo and Eve each 0.5 | ALT cannot distinguish assignment from preservation |
| D1 and D2 | Ali | Eve | D2 on ownership only |
| D1 and REVERSED | Ali | Ali | reversed observation replaces D2 |
| Withdraw second | Ali | open | only D1 remains |

At noise 0.1, the first prediction scored 0.904762 and the distinguishing ownership prediction scored 0.933333. The ambiguous pair each scored 0.487179. **All scores are uncalibrated.** In the separate arithmetic experiment the object itself is also an untyped candidate. Its weights differ from this typed implementation. Both keep the same leading predictions and ties. The 1,440 opaque token-order and noise combinations represent interventions on a single family. They contribute no independent families to the pilot.

A second, developer-authored example changes the vocabulary and reverses the ownership frame. One document yielded Sam as the carrier. The second yielded Kofi as the owner. Both ordinary-prose probes returned no answer. The first combines a relative clause, pronouns and a new form. The second uses unfamiliar paraphrases. Their first visible gaps are the requested relation and an unresolved alignment respectively. Attribution to any single linguistic feature would require additional controlled interventions. [Inputs](additional.json) and [native trace](trace.json) include the misses.

### First integration failure

On `contract_learning.Learning.test_one_then_two_and_withdraw` at reader revision 4, the holder was correct and the owner was open. The pending index still contained a task owned by the deleted site, and the first site's ownership dependency was missing. A one-shot wake had consumed the subscription. The repair tracks synchronous watches by live term, recomputes missing paths against surviving providers at publication and removes the owner's watches on withdrawal. The regression `Revision.test_last_provider_reopens_live_watch_only` removes two providers one at a time and then removes the owner. Incremental, restart and surviving-input views agree. The event journal retains the historical forecast. Recomputed answers cannot earn retroactive competence credit.

## Reproduce

Use a fresh Git checkout for the locked file endings. The legacy suites require NumPy and the SQuAD v1.1 dev cache or access to the original dataset URL. Run from the repository root with assertions enabled.

```sh
export PYTHONHASHSEED=42
python3 -B -m checks.lightsaber.run 1b
python3 -B -m unittest -v checks.lightsaber.contract_atomic checks.lightsaber.contract_frontier checks.lightsaber.contract_transfer
python3 -B -m checks.lightsaber.contract_transfer
python3 -B -m checks.lightsaber.trace > /tmp/native-trace.json
diff -u checks/lightsaber/trace.json /tmp/native-trace.json
for control in arithmetic frontier one_two scoring
do
    python3 -B checks/lightsaber/experiments/"$control".py || exit 1
done
for suite in checks tests acceptance
do
    python3 -B -m unittest discover -v -s "$suite" || exit 1
done
```

## Limits and next decision

This is one unfamiliar construction in a line-delimited scene with previously introduced participants. Aligned seed examples, a categorical observation model, a finite search vocabulary and an explicit question interface are assumptions. Question reading uses the learned frame and a final punctuation cue. Multiple unmatched clauses and ambiguous alignments can remain unresolved. A no-change self-read and an unrelated cause remain observationally indistinguishable. No general causal discovery, free-form language understanding or equivalence to a pretrained model has been established.

The structural generator resumes a bounded page. A capped reader exposure stays pending with no partial credit. Automated background resumption, richer guard and causal alternatives, general clause segmentation and a calibrated inquiry policy remain open. Projection rebuilding is synchronous. The tests exercise function and revision safety, not large-corpus throughput.

Before a broader claim, lock 12 independently authored lesson families and score the five paired comparisons against frozen and shuffled controls with their 24 foils. The development examples here are ineligible. Keep the 90% yield and 85% grounded correctness goals unmeasured until independent evaluation.
