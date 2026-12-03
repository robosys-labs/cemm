# M111 — Source-local perspective activation and independent utterance projection

## Changes

The opt-in situated reader can introduce an explicitly named speaker or addressee directly from the speech matrix as an opaque, source-local entity. A missing category is not a reason to reject the entire speech act. The native entity registry is used, the original source spans own the identities, and existing unique identities are resumed. A known incompatible participant or ambiguous reference is still rejected. No new entity is introduced inside the attributed content by this path. The category `person` is not asserted for an untyped named participant; the source projection is partial rather than closed agreement.

Independent utterances after an unresolved utterance can now be projected within the same attributed speech scope. Later clauses containing unresolved anaphoric dependencies, definite descriptions or entity references outside the fixed speaker/recipient pair are retained conservatively as open fragments. The implementation uses a bounded English dependency guard, not general semantic dependency inference.

For an immediately adjacent directed speech turn, if the prior recipient becomes the next explicitly named speaker, the prior speaker can supply a hypothesized recipient when no address is provided. The existing decoder evaluates that perspective in a fork. The unaddressed interpretation remains open; the hypothesis is scope-open and nonlexical rather than a verified claim. This is a bounded reciprocal-turn hypothesis, not general audience resolution, a calibrated probability, or proof that the previous speaker was addressed. No committed world states, executed events, durable entities or lexical definitions are created by this mechanism.

Three existing runtime modules changed, net +59 LOC. No seed changes, new runtime modules or external dependencies. Six new integrity tests. One inherited dialogue test was revised to distinguish an explicitly named, previously unintroduced recipient (now licensed as an opaque identity) from an unspecified, ambiguous or conditional recipient. The explicit new-name case is covered by the new tests; no ambiguous-reference protection was removed.

## Paired diagnostics

`evaluation/perspective111.py` was run unchanged against M110 and M111. Five authored answerable diagnostics, not a blind external benchmark: explicit named address, first-person named speaker, previously unintroduced third participant, name reuse across turns, and independently understood suffix after an unfamiliar utterance. M110 0/5; M111 5/5. All five additional control passages abstained on the tested unsupported queries in both versions. No unsupported positive on the case-specific scope/type controls. Only the adjacent reciprocal directed-turn control produced the new perspective hypothesis in M111, while its answer remained unknown. Durable entity and event counts were zero in all five answerable cases.

A new integrity test teaches `dax` in `You dax the box. You are warm.`, then corrects and withdraws the definition. The original independently attributed warmth remains retrievable throughout; the acquired operation is correctly inserted, replaced, then removed. The naked reported state and actions remain unsupported. A subsequent `It is warm` after an unresolved utterance is not projected by recency alone.

## Frozen realistic replay

Identical manifest SHA-256 `3d7e90e303695f100af63de12ba2af8e8883c174882c3f0920a929ed182c5dea`. M110 and M111: 7/25 graded correct, 6/25 agreement-based correct, 10/10 appropriate abstentions on unanswerable controls, one incorrect probable answer to an answerable question, 14/42 source units with lexical graph candidates. No broader external comprehension improvement. The Peter Rabbit passage's implicit group audience, nested permission/prohibition, descriptive speaker and ordinary event composition remain unresolved.

## Learning and integrity

Final run: all 125/125 active integrity tests passed in 87.382 seconds. Six lexical-learning episodes completed acquisition, correction, transfer and retention; two approved-source acquisitions completed transfer and retention; four consequence-learning episodes completed correction, transfer and retention. No stale effect or unconditional positive in the tested adaptive protocols. All three evaluation exit receipts equal zero.

## Reproduce

```sh
PYTHONPATH=. python evaluation/perspective111.py evaluation/perspective111_m111.json
PYTHONPATH=/absolute/path/to/M110 python evaluation/perspective111.py evaluation/perspective111_m110.json
PYTHONPATH=. python evaluation/realistic91.py evaluation/realistic111_situated.json --situated
PYTHONPATH=. python evaluation/adaptive103.py evaluation/adaptive111_situated
PYTHONPATH=. python -m unittest discover -s tests -v
```

## Limitations and next priorities

The situated profile is opt-in. The name boundary recognizer is a bounded capitalized-token heuristic; descriptive names, titles with punctuation, ambiguous aliases, arbitrary inferred recipients and group audience reasoning are not solved. The reciprocal-turn hypothesis does not yet make an independently answerable implicit dialogue. The suffix dependency guard is conservative and language-dependent. No production performance improvement or autonomous durable learning of participant relationships is claimed. The next architectural priority is a general role-dependency network that permits inference and correction over source-local identity, relational roles and perspective without constructing more surface-specific recovery pathways; measure the impact on realistic external passages rather than only paired diagnostic successes.
