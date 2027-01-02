"""Replace only the new conditional event effect at its real question boundary.

All readers still do their own binding and validation. A missing projection
also leaves the positional control with no event to apply.
"""
from collections import Counter
from dataclasses import replace
import json
from unittest.mock import patch

from cemm_lightsaber import recurrence
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from checks.lightsaber.change_eval import signature
from checks.lightsaber.composition_eval import BASE, HERE, PANEL, cases, digest, normalize

METHODS = ('first','last','left','right','copy')


def controls(action,examples):
    """For multiple demonstrations credit a control for any matching address."""
    candidates = {k:set() for k in METHODS}
    candidates['first'].add(action[0])
    candidates['last'].add(action[-1])
    for old,label in examples:
        if not label:
            continue
        candidates['copy'].add(label)
        for i,v in enumerate(old):
            if v!=label:
                continue
            if i<len(action):
                candidates['left'].add(action[i])
            if len(old)-i<=len(action):
                candidates['right'].add(action[i-len(old)])
    return candidates


def evaluate(method):
    protocol = json.loads((PANEL/'protocol.json').read_text())
    earlier = json.loads((HERE/'recurrence/audit.json').read_text())
    conditional = recurrence.conditional
    result = {}
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        totals,rows = Counter(),[]
        for i,(sid,story,query,answers) in enumerate(cases(BASE/name)):
            reader = Reader(seed=(),budget=protocol['budget'],observation_noise=protocol['noise'])
            journal = reader.journal()
            projected = []

            def alternative(q,match,exp,gaps,f,obligations):
                projected.append(f.action.address)
                words = tuple(w[0] for w in f.action.value)
                examples = []
                for source,report in zip(f.inputs[1::3],f.inputs[2::3]):
                    label = report.value[-1 if f.offset>0 else 0][0]
                    examples.append((tuple(w[0] for w in source.value),label))
                values = controls(words,examples)[method]
                if len(values)!=1:
                    return
                value, = values
                modified = replace(f,outputs=tuple((c,value) for c,_ in f.outputs))
                return conditional(q,match,exp,gaps,modified,obligations)

            with patch.object(recurrence,'conditional',alternative):
                p = reader.ask(story+'\n'+query)
                assert p.validation==validate(reader.snapshot(),p.request,p.solution,p.binding)
            assert journal==reader.journal()
            old = earlier[name]['assignments'][i]
            assert old[0]==sid
            key = signature(p)
            hit = p.best is not None and normalize(p.best) in set(map(normalize,answers))
            totals.update(questions=1,event_eligible=bool(projected),changed=key!=old[1],
                          answered=p.best is not None,correct=hit)
            if key!=old[1] or projected:
                rows.append([i,sid,key,hit,p.best,p.estimate])
        result[name] = dict(counts=totals,changes=rows)
    assert sum(p['counts']['questions'] for p in result.values())==504
    return result


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    name, = sys.argv[1:]
    assert name in METHODS
    print(json.dumps(evaluate(name),sort_keys=True))
