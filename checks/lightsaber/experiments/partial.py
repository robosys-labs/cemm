"""Symmetry tests on opaque controls. These never enter benchmark training."""
from itertools import product
from unittest.mock import patch
import json

from checks.lightsaber.contract_partial import D, train
from cemm_lightsaber import induction


def variants():
    for mirror,orient,reverse,order,source in product(
            (False,True),(False,True),(False,True),(False,True),('outcome','counter')):
        def flip(line,flag):
            return ' '.join(reversed(line.split())) if flag else line
        def units(key):
            return D[key].rstrip('.').split('. ')
        def observation(line):
            return flip(line,mirror)
        def event(line):
            return flip(line,reverse)
        rows = units('calibration')
        examples = [(observation(a),flip(b,orient)) for a,b in zip(rows[::2],rows[1::2])]
        if order:
            examples.reverse()
        inputs = [line for pair in examples for line in pair]
        one,two,change = units('prior')
        inputs.extend([observation(one),observation(two),event(change),flip(units(source)[0],orient)])
        story = '. '.join(inputs)+'.'
        a,b,action,query = units('probe')
        prompt = '. '.join([observation(a),observation(b),event(action),
                            observation(query.rstrip('?'))])+'?'
        expected = D['last' if source == 'outcome' else 'unchanged']
        r = train()
        answer = r.ask(story+' '+prompt)
        r.ingest(story,root='r',family='f')
        p = r.ask(prompt)
        with patch.object(induction.Frontier,'indirect_outcomes',return_value=()):
            off = train().ask(story+' '+prompt)
        yield dict(mirror=mirror,reverse_sensor=orient,reverse_event=reverse,
                   reverse_examples=order,label=source,expected=expected,local=answer.best,
                   persisted=p.best,disabled=off.best,weight=p.score(expected),
                   indirect=sum(bool(e.indirect) for e in r.learning_events()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    rows = list(variants())
    print(json.dumps(rows,sort_keys=True,indent=2))
    assert len(rows)==32
    assert all(t['local']==t['persisted']==t['expected'] and
               t['disabled'] is None and t['indirect']==1 for t in rows)
