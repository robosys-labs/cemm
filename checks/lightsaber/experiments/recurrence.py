"""Hold the action fixed while changing which role the earlier observations endorse."""
from itertools import product
import json
from unittest.mock import patch
from cemm_lightsaber import recurrence
from checks.lightsaber.contract_recurrence import D, train, text


def trials():
    for port,back,reverse,swap,recode,miss in product(range(3),*((False,True),)*5):
        translate = {ord(c):0x5400+ord(c) for name in ('base','second','third','query','outcome')
                     for c in D[name] if c.isalnum()} if recode else {}

        def line(tokens,flip):
            return ' '.join(reversed(tokens) if flip else tokens).translate(translate)

        def episode(name,i):
            pre,action,*_ = D[name].rstrip('.').split('. ')
            state,words = pre.split(),action.split()
            free = [w for w in words if w not in state]
            value = free[i]
            observed = state[:-1]+[value]
            prefix = line(state,back)+'. '+line(words,reverse)+'.'
            return prefix,prefix+' '+line(observed,back)+'.',value.translate(translate)

        a,b = [episode(k,port)[1] for k in ('base','second')]
        if swap:
            a,b = b,a
        prefix,_,expected = episode('third',port)
        _,full,actual = episode('third',(port+int(miss))%3)
        prompt = prefix+' '+line(D['query'][:-1].split(),back)+'?'
        r = train()
        r.ingest(a,root='a',family='a')
        assert not r.event_forecasts(prefix)
        r.ingest(b,root='b',family='b')
        f, = r.event_forecasts(prefix)
        assert f.structural and f.prediction==expected
        assert {e.owner for e in f.inputs}=={'a','b'}
        with patch.object(recurrence,'project',return_value=None):
            off = r.ask(prompt)
        p = r.ask(prompt)
        assert p.estimate==expected!=off.estimate and p.best is None
        r.ingest(full,root='c',family='c')
        t, = [t for t in r.event_transfers() if t.forecast.field]
        assert t.forecast.prediction==expected and t.forecast.prior==f.prior
        assert t.actual==actual and t.correct!=miss and t.updated!=f.prior
        assert r.event_transfers()==type(r).replay(r.journal()).event_transfers()
        r.retract('b')
        assert not any(t.forecast.field for t in r.event_transfers())
        yield dict(port=port,back=back,reverse=reverse,swap=swap,recode=recode,counter=miss,
                   forecast=f.prediction,actual=actual,hit=t.correct,disabled=off.estimate,
                   first=f.action.value[0][0],last=f.action.value[-1][0],
                   prior=f.prior,updated=t.updated)


def prose():
    r = train('dispatch','relocation')
    f, = (x for x in r.event_forecasts(D['journey']) if x.field)
    prompt = text('journey','request')
    with patch.object(recurrence,'project',return_value=None):
        off = r.ask(prompt)
    p = r.ask(prompt)
    assert p.estimate==f.prediction!=off.estimate
    outcomes = {}
    for label in ('arrival','alt','unrelated'):
        run = type(r).replay(r.journal())
        run.ingest(text('journey',label),root='c',family='c')
        t, = (x for x in run.event_transfers() if x.forecast.field)
        assert t.forecast.prior==f.prior and t.forecast.prediction==f.prediction
        outcomes[label] = dict(actual=t.actual,correct=t.correct,updated=t.updated)
    return dict(estimate=p.estimate,answer=p.best,disabled=off.estimate,outputs=f.outputs,
                prior=f.prior,outcomes=outcomes)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(dict(variants=list(trials()),prose=prose()),sort_keys=True,separators=(',',':')))
