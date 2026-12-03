# M97 — Persistent contextual meaning

## Objective
Maintain native contextual references across undecodable units, recover local nominal relationships using earlier source evidence, preserve temporal scope, and test the actual learning lifecycle. This is not generalized instance identity or a new knowledge store.

## Changes
- `meaning_graph.py`: `solve` retains actual source indices. `reference_hints` extracts agreed nominal evidence from prior positive lexical candidates; this is source-local familiarity, not a lexical or taxonomy lesson. Context-dependent spans are deferred, with source provenance. `discourse_frontier` records bounded (16 retained paths) antecedent alternatives, original source units, open units and dependent mention chains. Repeated same-kind indefinite introductions are kept ambiguous in this fallback. Unseen antecedent weight is explicitly unmeasured. `contextual_readout` permits an exact native match only when retained-path weight is at least 0.8 and margin is at least 0.35. Potential negated opposition blocks this provisional fallback. No closed proof or world assertion is created by it.
- `meaning_search.py`: source-owned nominal familiarity can provisionally resolve bare nominal possession; completed-action ambiguity remains guarded. `Candidate.context_indices` carries provenance.
- `continuous_meaning.py`: exposes source-addressed frontier before questioning, and shares the conditional readout between conversational and native queries. Strict verification does not use this fallback.
- `source_review.py`: preserves the `past` wrapper when reconsidering a recovered past-tense source relationship.

Runtime diff: 134 added, 11 removed Python lines (net +123), across four existing modules. No new runtime modules, seed changes or dependencies.

## Executed comparisons

| Metric | M96 | M97 |
|---|---:|---:|
| Authored contextual targets recovered | 0/4 | 4/4 |
| Unsupported positive controls | 0/15 | 0/15 |
| Executed world events in diagnostic | 0 | 0 |
| Frozen realistic conversational score | 4/25 | 4/25 |
| Manually reviewed structurally correct answers | 5/25 | 5/25 |
| Source units with lexical graph candidates | 8/40 | 8/40 |
| Appropriate unanswerable controls | 10/10 | 10/10 |
| Interactive learning, correction, transfer, retention | 5/6 | 5/6 |
| Published-source acquisition, transfer, retention | 2/2 | 2/2 |
| Explanation learning, correction, transfer, retention | 4/4 | 4/4 |
| Active semantic-integrity tests | 51/51 | 57/57 |

M97 recovers two conditional actor interpretations and two partially grounded nominal relations. In `A dog had a bone. Blark zorn. He went to a room.`, the retained paths assign 0.880797 to dog and 0.119203 to bone. These are relative heuristic weights, not calibrated probabilities; unseen antecedents are not accounted for. Strict question remains unknown. The present-tense and wrong-actor controls remain unknown. A second pronoun retains the original gap dependency. A potential contradictory source relation causes the provisional fallback to abstain.

In `A person has a norvel. Blark zorn. A child had norvel.`, M97 preserves `past(has(child,norvel))` using nominal evidence from source unit 0. Before teaching, after acquiring `Norvel is a device.`, and after withdrawal, the evidence transitions partial_agreement → closed_agreement → partial_agreement. M96 instead transitions open → closed_agreement → open. Original source text is unchanged. Contextual familiarity does not establish that norvel is a device.

The realistic benchmark remains unchanged: Aesop 0/5, beavers 3/5, Moon 1/5, Peter Rabbit 0/5, spending 0/5. The structurally correct beaver purpose answer still fails the frozen phrase scorer; no scorer change. No source reading errors. The narrative score is still poor; `He went sadly home` remains unresolved in the original passage. No new externally correct answers claimed.

## Reproduction
From this package root:

```
PYTHONPATH=. python -m unittest discover -s tests
PYTHONPATH=. python evaluation/context97.py evaluation/context97_replay.json
PYTHONPATH=. python -m evaluation.realistic91 evaluation/realistic_replay.json
PYTHONPATH=. python -m evaluation.adaptive92 evaluation/adaptive92_replay.json
PYTHONPATH=. python -m evaluation.adaptive93 evaluation/adaptive93_replay.json
```

The M96 paired contextual baseline was executed using the identical M97 diagnostic script with the M96 runtime on PYTHONPATH from a neutral directory. See `evaluation/context97_m96.json`, `evaluation/context97_m97.json`, `evaluation/realistic97_m97.json`, `evaluation/adaptive92_m97.json`, `evaluation/adaptive93_m97.json` and corresponding logs. The active suite completed 57 tests successfully (`evaluation/tests97_active.txt`). These are controlled authored diagnostics and observational external results, not a blind generalization measurement. The prior narrative96 diagnostic treated a cross-gap response as a no-positive control; M97 explicitly distinguishes conditional responses from strict proof, and does not retroactively change M96 receipts. Retired gates remain retired.

## Limitations and priorities
- Source-local nominal evidence still requires an earlier usable candidate. The next priority is activating mentions and partially grounded participants before candidate closure.
- The original kind handles remain shared in other pathways. The new repeated-introduction safeguard is bounded, not a generalized entity-instance model.
- Frontier weights are heuristic, bounded to retained paths; missing antecedents are explicitly uncertain. Potential-opposition filtering is conservative, not arbitrary contradiction reasoning.
- Unknown modifiers and operations still obstruct many external source units. No improvement in realistic accuracy or performance claimed. Additional bounded path projection costs computation; whole-passage rebase on knowledge revision remains.
- Next: source-owned mention identities and event roles independent of full clause decoding, locally revisable bindings, and acquisition from the resulting open fragments.
