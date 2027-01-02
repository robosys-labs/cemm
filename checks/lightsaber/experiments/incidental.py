"""Hold the original operand, evidence, frame and program weights fixed.

Reconstruct each original preferred continuation from its earlier support.
Apply only the competing explanation, without the new ranking or miss updates.
"""
from collections import Counter
import json

from cemm_lightsaber import learning, recurrence as m
from cemm_lightsaber.facade import Reader
from checks.lightsaber.change_eval import span
from checks.lightsaber.composition_eval import BASE, HERE, PANEL, cases, digest


def compare():
    cfg = json.loads((PANEL/'protocol.json').read_text())
    old = json.loads((HERE/'recurrence/audit.json').read_text())
    counts,items = Counter(),{}
    for name in cfg['independent']:
        assert digest(BASE/name)==cfg['sha256'][name]
        for sid,story in dict((i,s) for i,s,*_ in cases(BASE/name)).items():
            rows = old[name]['stories'][sid]['rows']
            reader = Reader(seed=(),budget=cfg['budget'],observation_noise=cfg['noise'])
            windows = reader.snapshot().analyze(story).attestations
            edges = {span(e):e for e in windows}
            for n,row in enumerate(rows):
                a,b,_,spans,kind,_,offset,flank,word,actual,novel,correct = row
                if word is None:
                    continue
                assert kind!='field'
                action = edges[a,b]
                history = tuple(m._pairs([e for e in windows if span(e)[1]<=a],'f'))
                search = len({k for ep in history for k in m._searches(ep)})
                inputs = [edges[tuple(s)] for s in spans]
                instances,votes = [],{}
                sites = set()
                for j in range(0,len(inputs),2):
                    x,y = inputs[j:j+2]
                    assert y.address.end<=a and m._consecutive(x,y)
                    ep = m.Episode(None,x,y,'f')
                    ports = [(offset,tuple(flank),tuple(flank))]
                    (key,item), = m._training(ep,action,None,None,m._align(x,action),ports)
                    site = key[0]
                    sites.add(site)
                    instances.append(item)
                    before,label,*_ = item
                    assert label
                    votes[str(j)] = 'f',m._label(m._programs(before,cfg['budget']),label,cfg['noise']),None
                assert len(sites)==1
                outputs = dict(m._programs(site,cfg['budget']))
                codes = tuple(outputs)+(m._NULL,)
                prior = m._mass(learning.posterior(votes,codes),codes)
                winner = learning._winner(dict(prior))
                assert outputs[winner]==word
                comparison = m._compare(site,action,instances,prior,search,cfg['noise'])
                revised = outputs.get(learning._winner(dict(comparison.weights)))
                assert revised is None or revised==word
                counts['matched'] += 1
                counts[('hit' if correct else 'error')+('_kept' if revised else '_displaced')] += 1
                items.setdefault(sid,[]).append([n,a,word,correct,comparison.search,comparison.cue,
                    comparison.chance,dict(prior)[winner],dict(comparison.weights)[winner],
                    dict(comparison.weights)[m._NULL],revised])
    assert counts['matched']==417
    return dict(counts=counts,items=items)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(compare(),sort_keys=True,separators=(',',':')))
