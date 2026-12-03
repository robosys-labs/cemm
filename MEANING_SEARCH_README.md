# M67 — meaning-first candidate simulation (experimental)

This branch deliberately resumes from M65, not the M66 spaCy/student branch.
All 28 inherited M65 runtime and seed files retain their original hashes.
`cemm_grounded/meaning_search.py` is an opt-in research module. Default
`Engine.read()` is unchanged. There is no spaCy, neural-model, or new
mandatory dependency and no new seed vocabulary. This is not an automatic
source-admission mechanism.

## Try it

```python
from cemm_grounded import Engine, atom
from cemm_grounded.meaning_search import search, fork_hypothesis
from cemm_grounded.model import decode

with Engine(chronological=True, diagnostics=False) as engine:
    ada = engine.introduce('Ada', 'person')
    door_a = engine.introduce('door', 'door')
    door_b = engine.introduce('door', 'door')
    engine.observe(atom('state', subject=door_a, dimension='locked', value=True))
    engine.observe(atom('state', subject=door_b, dimension='locked', value=False))
    text = 'Ada opened the door.'
    result = search(engine.w, text)
    candidate = result['winner']
    print(decode(candidate['meaning']), candidate['score'])
    # Optional: evaluate in an isolated hypothetical world, NEVER source proof.
    trial = fork_hypothesis(engine.w, text, candidate)
    print(trial.ask(atom('state', subject=door_b, dimension='open', value=True)))
```

`search` returns candidate meanings, per-feature scores, exact source offsets,
retained spans, candidate-budget exhaustion, and rejected reasons. `winner`
means a preferred hypothesis, not verified language understanding. In a tie
or exhausted search the experiment does not select a winner. A novel action
word can propose multiple native senses in a bounded situated island. Supply
`observed_after` only from independently available outcome observations;
never pass the question you are attempting to prove as an observation.
`possible_premises` are separately testable proposed nominal relations, not
learned facts. `fork_hypothesis` puts the deferred spans into native fragments
and can test those premises. The returned disposable world is NOT the original
journal and must not be used to certify the interpretation as source truth.

## Evaluation

Run `PYTHONPATH=. python -m unittest discover -s tests -p test_meaning_search67.py -v`
and `PYTHONPATH=. python evaluation/meaning_search67_controls.py`.
The matched external harness accepts a separate JSON source input array.
`evaluation/meaning_search67_input_manifest.json` identifies the exact input
fingerprints, source URLs, and excerpt boundaries; prior source bodies are not
redistributed here. The receipts include failed controls and all ranked
candidates (up to the configured retention bound).

The current generator is bounded, not a complete semantic chart. It recognizes
copular and counted possession anchors plus known native frames with two to
four roles. Unknown past-shaped event anchors require actual surrounding
participants. It still uses lexical span and punctuation cues. Only one
preferred interpretation is selected per source unit. Native simulation has
not eliminated the need to learn scope, attachment, composition and lexical
meaning. See VALIDATION.md for the measured limitations.
