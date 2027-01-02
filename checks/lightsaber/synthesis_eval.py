"""Rebuild the source-only chart and test interventions on disjoint paths."""
from collections import Counter
from hashlib import sha256
from itertools import product, groupby
import json
from pathlib import Path
import sys
from unittest.mock import patch

from cemm_lightsaber import facade, induction, synthesis
from .composition_eval import cases, digest, PANEL, BASE
from .diagnostics import code

DIR = Path(__file__).parent/'synthesis'


def snapshot(p):
    return [p.best,p.estimate,list(p.validation.open_dependencies),
            [[i,b.value,b.weight] for i,b in enumerate(p.solution.bindings,1)],
            [[e.address.document,e.address.start,e.address.end]
             for e,_,_ in p.validation.replay_trace]]


def switches():
    d = json.loads((DIR/'switch.json').read_text())
    r = facade.Reader(seed=())
    for i,doc in enumerate(d['episodes']):
        r.ingest(doc,root=str(i),family=str(i))
    before = r.journal()
    rows = []
    # Each control changes only the internal connection. The external
    # operand positions, both queries and distractors stay fixed.
    for mask in product(range(2),repeat=len(d['new'])):
        parts = [part.split('. ') for part in d['new']]
        clauses = [tuple(x.rstrip('.') for x in pair)[::(-1 if bit else 1)]
                   for pair,bit in zip(parts,mask)]
        for cross in (0,1):
            units = [v for pair in clauses for v in pair]
            if cross:
                x,y = d['names'][2]
                units[2:4] = [u.replace(x,y) if x in u else u.replace(y,x) for u in units[2:4]]
            story = '. '.join(units)+'.'
            prior = r.meaning_preview(story)
            assert prior.complete
            for i in (0,1):
                a = d['names'][0][i]
                v = d['names'][-1][i^cross]
                assert any(p.values == (a,v) and not p.inverse for p in prior.pending)
                for direction,q,expected in [(1,d['forward'].format(a),v),
                                              (-1,d['inverse'].format(v),a)]:
                    text = story+'\n'+q
                    result = r.ask(text)
                    with patch.object(synthesis,'extend',side_effect=lambda *a:a[-1]):
                        off = r.ask(text)
                    assert result.best == expected and off.estimate is None
                    rows.append([mask,cross,i,direction,expected,result.best,off.best])
    assert r.journal() == before and len(rows) == 64
    return rows


def trace():
    d = json.loads((DIR/'atomic.json').read_text())
    r = facade.Reader(seed=())
    text = d['third']+'\n'+d['forward']
    old = snapshot(r.ask(text))
    for n in ('first','second'):
        r.ingest(d[n],root=n,family=n)
    record = r.journal()
    p, = [p for p in r.meaning_preview(d['third']).pending if not p.inverse]
    learned = snapshot(r.ask(text))
    assert snapshot(facade.Reader.replay(record).ask(text)) == learned
    r.retract('first')
    tentative = snapshot(r.ask(text))
    r.retract('second')
    assert snapshot(r.ask(text)) == old
    assert old[1] is None and learned[0] and tentative[1] and not tentative[0]
    return dict(original=old,after=learned,after_one_withdrawal=tentative,
                after_both_withdrawals=old,restored_prior_cut=learned,weights=p.weights,
                program=p.signature,arguments=p.path.nodes,cue=p.cue,
                functions={fn.__qualname__: code(fn) for fn in (
                    synthesis._grow,synthesis._Frontier.document,synthesis.extend,
                    induction.project,facade._question,induction.solve)})


def panel():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    r = facade.Reader(seed=())
    before = r.journal()
    result, counts = [], [Counter(),Counter()]
    for name in protocol['independent']:
        assert digest(BASE/name) == protocol['sha256'][name]
        for sid, items in groupby(cases(BASE/name),key=lambda row:row[0]):
            group = list(items)
            story = group[0][1]
            s = r.snapshot()
            exp = s.analyze(story)
            # The preview API receives only the original source.
            t = r.meaning_preview(story)
            measurements = []
            default = len(exp.attestations)*s.budget
            for i, summary in enumerate(counts):
                if i and not t.complete:
                    t = t.resume(3*default)
                totals = dict(stories=1,questions=len(group),work=t.work,
                              paths=len(t.paths),with_paths=bool(t.paths),
                              explanations=len(t.explanations),
                              partial=sum(x.partial for x in t.explanations),
                              with_explanations=bool(t.explanations),
                              forecasts=sum(not p.inverse for p in t.pending),
                              inverses=sum(p.inverse for p in t.pending),
                              trials=len(t.trials),matches=sum(x.matched for x in t.trials),
                              incomplete=not t.complete)
                summary.update(totals)
                measurements.append(list(totals.values()))
            result.append([name,sid,sha256(story.encode()).hexdigest(),measurements])
    assert before == r.journal() and len(result)==116 and counts[0]['questions']==504
    return dict(columns=list(totals),budgets=[1,4],summary=counts,records=result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    report = dict(switches=switches(),control=trace(),panel=panel())
    value = json.dumps(report,allow_nan=False,sort_keys=True)
    if '--verify' in sys.argv:
        assert json.loads(value) == json.loads((DIR.parent/'revision'/'synthesis.json').read_text())
        print('Verified both work budgets, paired interventions, replay and withdrawal.')
    else:
        print(value)
