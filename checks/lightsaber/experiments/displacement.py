"""Move both absolute positions while keeping the learned field accessible."""
from itertools import product
import json
from unittest.mock import patch

from cemm_lightsaber import recurrence as m
from cemm_lightsaber.facade import Reader
from checks.lightsaber.contract_correspondence import V
from checks.lightsaber.experiments.position import controls


def run():
    for i,flip,back,recode,left,right in product(range(2),repeat=6):
        example = V[('before','changed')[i]]
        body,act = V['prefix'][:-1].split('. ')
        words = act.split()
        words = words[left:len(words)-right]
        alphabet = ''.join((example,V['prefix'],V['quiz'],*V['reports']))
        mapping = {ord(x):ord(x)+0x5800 for x in alphabet if x.isalnum()} if recode else {}

        def orient(s,inv):
            return (' '.join(reversed(s.split())) if inv else s).translate(mapping)

        first,trigger,observed = example[:-1].split('. ')
        lesson = '. '.join([orient(first,back),orient(trigger,flip),orient(observed,back)])+'.'
        prefix = orient(body,back)+'. '+orient(' '.join(words),flip)+'.'
        question = prefix+' '+orient(V['quiz'][:-1],back)+'?'
        reader = Reader(seed=())
        reader.ingest(lesson,root='r',family='a')
        f, = [x for x in reader.event_forecasts(prefix) if x.field]
        alternatives = controls(m._words(f.action),
                         [(m._words(f.inputs[1]),observed.split()[-1].translate(mapping).casefold())])
        p = reader.ask(question)
        with patch.object(m,'project',return_value=None):
            off = reader.ask(question)
        assert p.estimate==f.prediction!=off.estimate and p.best is None
        assert all(f.prediction.casefold() not in terms for terms in alternatives.values())
        for contrary in (False,True):
            r = Reader.replay(reader.journal())
            outcome = orient(V['reports'][i^contrary][:-1],back)+'.'
            r.ingest(prefix+' '+outcome,root='s',family='b')
            t, = [v for v in r.event_transfers() if v.forecast.field]
            assert t.forecast.prediction==f.prediction and t.forecast.prior==f.prior
            assert t.correct!=contrary and t.updated!=f.prior
            reloaded = Reader.replay(r.journal())
            assert reloaded.event_transfers()==r.event_transfers()
            r.retract('r')
            assert not any(v.forecast.field for v in r.event_transfers())
            yield [i,flip,back,recode,left,right,contrary,p.estimate,off.estimate,t.actual,t.correct,
                   [method for method,terms in alternatives.items() if t.actual.casefold() in terms]]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(list(run()),separators=(',',':')))
