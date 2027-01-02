"""Record the same interventions against either checkout, before scoring.

Run as a module for the current reader. Set PYTHONPATH to the older
checkout and run this file by absolute path for the original behavior.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/name).read_text())


def record(r,p):
    assert p.validation==validate(r.snapshot(),p.request,p.solution,p.binding)
    return dict(estimate=p.estimate,answer=p.best,revision=p.revision,
                roots=sorted(p.observation_roots),open=p.validation.open_dependencies,
                candidates=[[b.value,b.weight,b.missing] for b in p.solution.bindings],
                spans=[[e.address.document,e.address.start,e.address.end]
                       for e,_,_ in p.validation.replay_trace])


def audit():
    d = read('revision/controls.json')
    demo = read('episodes.json')
    results = {}
    for label,lessons in [('split',[demo['D1'],demo['D2']]),
                          ('packed',[demo['D1']+'\n'+demo['D2']])]:
        r = Reader(seed=demo['SEED'],observation_noise=0)
        for i,doc in enumerate(lessons):
            r.ingest(doc,root=str(i),family='a')
        trials = r.learning_events()
        probes = [record(r,r.forecast(demo['Q'],k,demo['KEY'])) for k in ('H','O')]
        results[label] = dict(probes=probes,updates=len(trials),
                              scored=sum(t.score is not None for t in trials))
    cases = {}
    for family,lessons,field,query in [
            ('opaque',['left','right'],'next','question'),
            ('changed_cue',['left','right'],'shift','question'),
            ('prose',['open','changed'],'fresh','ask')]:
        r = Reader(seed=())
        prompt = d[field]+'\n'+d[query]
        def observe(reader):
            before = reader.journal()
            result = record(reader,reader.ask(prompt))
            assert reader.journal()==before
            return result
        cold = observe(r)
        r.ingest(d[lessons[0]],root='a',family='same')
        old = r.journal()
        first = observe(r)
        r.correct('a',d[lessons[1]],new_root='b')
        replacement = observe(r)
        r.retract('b')
        empty = observe(r)
        assert empty['estimate']==cold['estimate']
        assert first==observe(Reader.replay(old))
        cases[family] = dict(prompt_sha256=sha256(prompt.encode()).hexdigest(),
                             cold=cold,first=first,corrected=replacement,withdrawn=empty)
    results['swaps'] = cases
    return results


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    text = json.dumps(audit(),indent=1,sort_keys=True,allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(text)==read('revision/probes.json')
        print('Verified packaging, evidence swaps and reinstatement.')
    else:
        print(text)
