"""Test two prospective bindings from separately aligned windows, before any queries."""
from collections import Counter
import json
from cemm_lightsaber import recurrence
from cemm_lightsaber.facade import Reader
from checks.lightsaber.composition_eval import PANEL, BASE, cases, digest
from checks.lightsaber.change_eval import span
from checks.lightsaber.recurrence_eval import frozen


def pair(f):
    return (frozen(f),tuple((span(p.source),span(p.context),p.positions,p.offset,p.flank,
                            p.order,p.prediction) for p in f.partners))


def replay(f,documents,story,cfg):
    """Intervene on each earlier root at the public facade, before the outcome."""
    reader = Reader(seed=(),budget=cfg[0],observation_noise=cfg[1])
    for key,source in documents:
        reader.ingest(source,root=key,family=key)
    prefix = story[:span(f.action)[1]]

    def present(r):
        return any(v.partner and v.partner.prediction==f.partner.prediction and
                   v.prediction==f.prediction and v.offset==f.offset and
                   v.partner.offset==f.partner.offset for v in r.event_forecasts(prefix))

    journal = reader.journal()
    assert present(reader) and present(Reader.replay(journal))
    assert reader.journal()==journal
    intervention = {}
    for key,_ in documents:
        again = Reader.replay(journal)
        again.retract(key)
        intervention[key] = present(again)
    if documents:
        assert not present(Reader(seed=(),budget=cfg[0],observation_noise=cfg[1]))
    return intervention


def evaluate():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    cfg = protocol['budget'],protocol['noise']
    results = {}
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        history,documents = [],[]
        result = {n:dict(counts=Counter(),rows=[]) for n in range(3)}
        for sid,story in dict((i,s) for i,s,*_ in cases(BASE/name)).items():
            reader = Reader(seed=(),budget=cfg[0],observation_noise=cfg[1])
            reader.ingest(story,root=sid,family=sid)
            edges = reader.snapshot().views['attestations']
            fresh = Reader(seed=(),budget=cfg[0],observation_noise=cfg[1])
            cold,prefixes = set(),{}
            for n,res in result.items():
                if len(history)<n:
                    continue
                prior = [ep for episodes in history[-n:] for ep in episodes] if n else []
                trace = recurrence.observe(edges,*cfg,earlier=prior)
                c = res['counts']
                c.update(stories=1,incomplete=len(trace.incomplete),
                         pending=sum(bool(f.partners) for f in trace.pending))
                for t in trace.trials:
                    f = t.forecast
                    if not f.partners:
                        continue
                    assert all(span(p.source)[1]<=span(f.inputs[0])[0] and
                               p.source.owner==f.inputs[0].owner and p.context.owner==sid and
                               span(p.context)[1]<=span(f.action)[0] for p in f.partners)
                    assert span(f.action)[1]<=span(t.report)[0]
                    end = span(f.action)[1]
                    if end not in prefixes:
                        prefixes[end] = fresh.snapshot().analyze(story[:end]).attestations
                    new = recurrence.observe(prefixes[end],*cfg,earlier=prior,last_only=True)
                    assert pair(f) in {pair(v) for v in new.pending}
                    # Removing the new event's history must prevent the second binding.
                    off = recurrence.observe((f.action,),*cfg,earlier=prior)
                    assert not any(p.partners for p in off.pending)
                    p = f.partner
                    group = 'weak' if f.gain<0 else 'role'
                    if not p:
                        c[group+'_ambiguous'] += 1
                        continue
                    key = (span(f.action),p.offset,p.prediction,f.offset,f.prediction)
                    if n and (key in cold or all(e.owner==sid for e in f.inputs)):
                        c['already_local'] += 1
                        continue
                    if n==0:
                        cold.add(key)
                    other = recurrence._observe(t.report,p.offset,p.flank)
                    novel = all(w.casefold() not in recurrence._words(edge)
                                for w in (f.prediction,p.prediction)
                                for edge in (*f.inputs,p.source))
                    c[group+'_calls'] += 1
                    c[group+'_individual'] += t.correct
                    c[group+'_hits'] += t.pair_correct
                    c[group+'_novel_hits'] += t.pair_correct and novel
                    # Conditional positional control, given both output slots.
                    c[group+'_edge_hits'] += bool(other and t.actual and
                        other.casefold()==recurrence._words(edges[0])[0] and
                        t.actual.casefold()==recurrence._words(f.action)[-1])
                    retained = replay(f,documents[-n:] if n else [],story,cfg) if t.pair_correct else {}
                    res['rows'].append(dict(story=sid,group=group,source=f.inputs[0].owner,
                        training=[span(p.source),*map(span,f.inputs)],context=span(p.context),
                        action=span(f.action),report=span(t.report),offsets=[p.offset,f.offset],
                        forecast=[p.prediction,f.prediction],observed=[other,t.actual],
                        hit=t.pair_correct,novel=novel,**(dict(retained_after_removing=retained) if retained else {})))
            history.append(list(recurrence._pairs(edges,sid)))
            documents.append((sid,story))
        results[name] = result
    return results


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(evaluate(),sort_keys=True,separators=(',',':')))
