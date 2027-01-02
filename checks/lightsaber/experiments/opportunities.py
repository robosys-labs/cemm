"""Post-hoc opportunity audit, never fed back into question scoring."""
from collections import Counter
import json

from cemm_lightsaber import transitions
from cemm_lightsaber.facade import Reader
from checks.lightsaber.composition_eval import PANEL, BASE, cases, digest


def diagnose():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    previous = transitions.Trace()
    counts,examples = Counter(),[]
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        for sid,story in dict((i,s) for i,s,*_ in cases(BASE/name)).items():
            reader = Reader(seed=(),budget=protocol['budget'],observation_noise=protocol['noise'])
            edges = reader.snapshot().analyze(story).attestations
            current = transitions.observe(edges,protocol['budget'],protocol['noise'],previous)
            counts.update(stories=1,observed=len(current.events),pending=len(current.pending))
            for status,forecasts in [('measured',[t.forecast for t in current.events]),
                                     ('pending',current.pending)]:
                for f in forecasts:
                    prior = [t for t in current.events if t.report.address.end<=f.origin.address.start]
                    same = [t for t in prior if t.forecast.site.pattern==f.site.pattern]
                    other = [t for t in previous.events if t.forecast.site.pattern==f.site.pattern]
                    eligible = [t for t in same+other if f.participants.isdisjoint(t.forecast.participants)]
                    fields = [t for t in (*prior,*previous.events) if t.forecast.site.relation==f.site.relation]
                    shared = [t for t in eligible if t in fields]
                    for key,rows in [('same_action_within',same),('same_action_prior_sources',other),
                                     ('same_action_disjoint',eligible),('same_field',fields),
                                     ('same_action_and_field_disjoint',shared),('reused',f.rows)]:
                        counts[status+'_'+key] += int(bool(rows))
                    if same or other or f.rows:
                        examples.append(dict(panel=name,story=sid,action=f.site.pattern,
                                             start=f.action.address.start,status=status,
                                             matched=len(same)+len(other),reused=bool(f.rows)))
            previous = transitions.Trace(previous.events+current.events,
                                         previous.changes+current.changes,equations=current.equations)
    assert counts['stories']==116
    return dict(counts=counts,examples=examples)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    print(json.dumps(diagnose(),sort_keys=True,indent=2))
