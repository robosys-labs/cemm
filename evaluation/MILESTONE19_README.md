# CEMM Grounded Nucleus — Milestone 19

A standard-library Python engine for source-relative native meaning, reviewed
lexical acquisition, constrained composition and replay-verifiable answers.
This archive is the continuation of Milestone 18, selectively integrating
architectural lessons from the separately supplied alternate Milestone 16.
No model, network, or external dependency is required.

## What changed

- Native semantic contracts and the English lexical overlay are packaged
  separately; the existing English interpreter consumes their collision-checked
  merged view. English composition still contains language-specific rules.
- An opt-in `native` lexical adapter accepts directly reviewed kinds, property
  values, relationships and scope operators. It has no English fallback. Typed
  role closure consumes each operand once and retains unresolved ambiguity.
  Explicit role order is needed when native constraints do not determine roles.
- Native bindings are journaled, replayed and withdrawable. Unknown words have
  exact source spans and targeted clarification questions. The adapter does not
  infer arbitrary words or assert a proposition when any atomic piece is missing.
- English composition retains positive shared-subject state conjuncts when a
  sibling property is unknown, preserving the whole-source incompleteness. No
  standalone claim is projected from an incomplete disjunction.
- Analogy, intended transfer, typed nominal state restriction and distinct
  source/destination endpoints share the native graph. Omitted query operands
  become distinct variables; an intended event is not a witnessed occurrence.

## Direct lexical acquisition

```python
from cemm_grounded import Engine
with Engine(language_adapter='native') as c:
    c.introduce('Vega', 'router')
    c.read('Vega zeni.')
    c.respond(c.clarifications()[0], {
        'piece': {'type':'property','dimension':'online','value':True}
    })
    answer = c.ask('zeni Vega?')
    assert answer['complete'] and c.verify(answer)
    c.unbind_word('zeni')  # replay restores the original lexical gap
```

`bind_word(surface, piece)` accepts one reviewed Unicode word and a native kind,
property, action or operator. Action `role_order` is an optional explicit list of
all required frame roles in participant order (excluding the action token).
Without it, role assignment requires a unique type-compatible native result.
The controlled grammar is intentionally small: one atom per leaf, explicit
infix conjunction/disjunction, prefix unary scope. No broad natural-language
word-order, morphology, punctuation, or multilingual coverage is claimed.

## English prose

```python
from cemm_grounded import Engine
with Engine() as c:
    c.read('Like your refrigerator, heat pumps use electricity to transfer heat '
           'from a cool space to a warm space.')
    for question in ('What do heat pumps use?', 'What do heat pumps transfer?',
                     'Why do heat pumps use electricity?'):
        result = c.ask(question)
        assert result['complete'] and c.verify(result)
    assert not c.ask('What did heat pumps transfer?')['complete']
```

This is a development example from the alternate archive, not a held-out result.
The source is https://www.energy.gov/articles/pump-your-savings-heat-pumps.

## Reproduce

Run from the unpacked archive root:

```sh
python -m unittest discover -s tests -v
sha256sum -c evaluation/runtime19.sha256
PYTHONPATH=. python evaluation/generalization19.py evaluation/reproduced19.json
PYTHONPATH=. python evaluation/benchmark.py evaluation/reproduced_masked.json
PYTHONPATH=. python evaluation/run_holdout.py evaluation/reproduced_prior_holdout.json
PYTHONPATH=. python evaluation/generalization18.py evaluation/reproduced_m18_trial.json
PYTHONPATH=. python evaluation/time_read.py evaluation/reproduced_timing.json
```

The CLI (`python -m cemm_grounded --help`) exposes the native adapter and
reviewed binding operations. Default `Engine()` continues to use English.
`Engine(seed=...)` still accepts a complete merged semantic seed; callers
using the packaged seed files directly must merge with `seed.load_seed()`.

## Result and limitations

36/36 invariant tests; 60/60 new controlled lexical cases after explicit
clarification with 50–80% of **all word tokens** unknown, across eight bounded
semantic schemas. All 60 ask exactly for the missing words; none asserts the
complete atom before teaching. Previous 21/21 development, 17/21 vocabulary
holdout and 20/20 directional scores retained. The new unchanged external
prose control yields 0/8 fully grounded, 1/8 partial and 0/2 verified positive
native probes, unchanged from M18. This is not reliable open-domain reading.
See VALIDATION.md for the initial scoring discrepancy, scope, performance and
remaining limitations. Prior documentation and evidence are retained under
`evaluation/`.

Journal profile: `grounded-episode/19`. Older databases require replay into a
new journal; automatic migration is not implemented. Do not modify the live
seed dictionaries; speculative branches share the read-only seed.
