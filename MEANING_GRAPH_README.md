# M68 connected meaning search

```python
from cemm_grounded import Engine, atom
from cemm_grounded.meaning_graph import connected_search, fork_graph

with Engine(chronological=True, diagnostics=False) as e:
    ada = e.introduce('Ada', 'person')
    a = e.introduce('door', 'door')
    b = e.introduce('door', 'door')
    for door in (a, b):
        e.observe(atom('state', subject=door, dimension='locked', value=True))
    result = connected_search(
        e.w, 'Ada unlocked the door. Ada opened the door.',
        observed_after=[atom('state', subject=b, dimension='open', value=True)]
    )
    if result['winner']:
        trial = fork_graph(e.w, result['winner'])
        print(result['winner']['choices'])
        print(trial.ask(atom('state', subject=b, dimension='open', value=True)))
```

The observation must be independent, not the answer you hope to establish.
The original world never receives hypothetical state or lexical updates.
`solve(world, groups)` also accepts native `Choice` objects from another
adapter. Each group represents alternatives for one owned source unit;
ordered groups compose in a bounded search. Scores are not probabilities.
`shared_hypotheses` are common non-event projections among retained complete
paths, not verified facts. The result contains native objects (use the
existing `model.encode` for terms); deferred spans are relative to the
corresponding unit's text. Default ingestion is unchanged. See VALIDATION.md
for benchmarks, errors, scope tradeoffs and precise limitations.
