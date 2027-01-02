"""Supplementary prior-document exposure. No queries, reference values or filtering by topic."""
from collections import Counter
import json
from cemm_lightsaber import recurrence
from cemm_lightsaber.facade import Reader
from checks.lightsaber.composition_eval import PANEL, BASE, cases, digest, normalize
from checks.lightsaber.change_eval import span


def key(f):
    return (span(f.action),f.field,f.site.targets,f.offset,f.frame,normalize(f.prediction))


def diagnose():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    cfg = protocol['budget'],protocol['noise']
    results = {}
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        history = []
        totals = {}
        for n in (1,2):
            totals[n] = dict(counts=Counter(),hits=[])
        for sid,story in dict((i,s) for i,s,*_ in cases(BASE/name)).items():
            reader = Reader(seed=(),budget=cfg[0],observation_noise=cfg[1])
            reader.ingest(story,root=sid,family=sid)
            edges = reader.snapshot().views['attestations']
            cold = recurrence.observe(edges,*cfg)
            known = {key(t.forecast) for t in cold.trials if t.forecast.prediction}
            for n,res in totals.items():
                if len(history)<n:
                    continue
                prior = [ep for episodes in history[-n:] for ep in episodes]
                trace = recurrence.observe(edges,*cfg,earlier=prior)
                c = res['counts']
                c.update(stories=1,incomplete=len(trace.incomplete),trials=len(trace.trials),
                         pending=len(trace.pending),removed=len(known-{key(t.forecast) for t in
                             trace.trials if t.forecast.prediction}))
                for t in trace.trials:
                    f = t.forecast
                    if not f.prediction or key(f) in known or all(e.owner==sid for e in f.inputs):
                        continue
                    kind = 'field' if f.field else 'role' if f.gain>=0 else 'weak'
                    novel = not any(normalize(f.prediction) in recurrence._words(e) for e in f.inputs)
                    c[kind+'_calls'] += 1
                    c[kind+'_hits'] += t.correct
                    c[kind+'_novel'] += novel
                    c[kind+'_novel_hits'] += t.correct and novel
                    if t.correct:
                        res['hits'].append(dict(story=sid,kind=kind,novel=novel,
                            source=[(e.owner,span(e)) for e in f.inputs],action=span(f.action),
                            report=span(t.report),prediction=f.prediction,gain=f.gain,
                            offset=f.offset,frame=f.frame))
            history.append(list(recurrence._pairs(edges,sid)))
        results[name] = totals
    return results


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(diagnose(),sort_keys=True,indent=2))
