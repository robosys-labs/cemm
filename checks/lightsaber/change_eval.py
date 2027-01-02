"""Reproduce all event updates from original source prefixes before asking.

The passage is the only learning input. Score cold questions with and
without the transition projection. Retain negatives and all denominators.
"""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import transitions
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from .role_snapshots import expected as snapshot
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .discovery_eval import projection


def span(edge):
    return edge.address.start,edge.address.end


def frozen(f):
    return (span(f.origin),span(f.action),f.site.block,f.site.targets,f.site.arguments,
            f.site.before,f.outputs,f.prior,f.prediction,tuple(map(span,f.inputs)))


def signature(p):
    return sha256(repr(projection(p)).encode()).hexdigest()


def source(passage,budget,noise):
    # One journal per independent passage. This instance never answers a
    # question. No duplication of evidence for multiple probes on a story.
    r = Reader(seed=(),budget=budget,observation_noise=noise)
    r.ingest(passage,root='r',family='f')
    replay = Reader.replay(r.journal())
    events,changes = r.transition_events(),r.state_changes()
    assert replay.transition_events()==events and replay.state_changes()==changes
    assert r.semantic_snapshot()==replay.semantic_snapshot()
    index = transitions.index(r.snapshot(),noise)
    local = transitions.observe(r.snapshot().views['attestations'],budget,noise,family='f')
    assert (local.events,local.changes)==(index.events,index.changes)
    open_states = [(span(f.before.edge),f.prediction,list(map(span,f.inputs)))
                   for f in transitions.successors(local,transitions.Trace(),noise)]
    counts = Counter(stories=1,prior_reader_updates=len(r.learning_events()),
                     reports=len(changes),events=len(events),stories_with_events=int(bool(events)),
                     pending=len(local.pending),pending_reuse=sum(bool(f.rows) for f in local.pending),
                     state_projections=len(open_states),incomplete=len(local.incomplete),
                     stories_with_reports=int(bool(changes)),stories_with_write=0,
                     prior_transfers=0,prior_hits=0,prior_errors=0,prior_abstentions=0,
                     write=0,read=0,unrelated=0,unresolved=0,prior_proposals=0,updated=0,
                     duplicates=0,ambiguous_measurements=0,identity_links=0,field_maps=len(index.equations))
    counts['different_values'] = sum(c.actual.casefold()!=c.before.value.casefold() for c in changes)
    counts['different_frames'] = sum(c.before.field!=c.after.field for c in changes)
    counts['partial_reports'] = sum('cut' in c.before.edge.path or 'cut' in c.after.edge.path
                                    for c in changes)
    counts['stories_with_write'] = int(any(t.preference=='write' for t in events))
    trace,seen,forecasts = [],set(),{}
    for t in events:
        f = t.forecast
        assert f.origin.address.end<=f.action.address.start
        assert f.action.address.end<=t.report.address.start
        assert all(e.address.end<=f.origin.address.start for e in f.inputs)
        end = f.action.address.end
        if end not in forecasts:
            forecasts[end] = {frozen(u) for u in Reader(seed=(),budget=budget,observation_noise=noise).transition_forecasts(passage[:end])}
        assert frozen(f) in forecasts[end]
        key = tuple(map(span,(f.origin,f.action,t.report)))
        if key in seen:
            counts['duplicates'] += 1
        seen.add(key)
        counts[t.preference] += 1
        counts['ambiguous_measurements'] += len(t.readings)>1
        counts['identity_links'] += bool(f.identity)
        counts['updated'] += f.prior!=t.updated
        if f.basis:
            counts['prior_proposals'] += 1
        if f.rows:
            counts['prior_transfers'] += 1
            if f.prediction is None:
                counts['prior_abstentions'] += 1
            elif normalize(f.prediction)==normalize(t.actual):
                counts['prior_hits'] += 1
            else:
                counts['prior_errors'] += 1
        trace.append(dict(spans=key,target=f.site.targets,before=f.site.before,
                          arguments=f.site.arguments,outputs=f.outputs,prior=f.prior,
                          prediction=f.prediction,actual=t.actual,updated=t.updated,
                          inputs=list(map(span,f.inputs)),preference=t.preference,
                          measurements=len(t.readings),alignment=list(map(span,t.alignment))))
    reports = [(span(c.before.edge),span(c.after.edge),c.before.key,c.before.value,c.actual,
                c.prior,c.updated) for c in changes]
    r.retract('r')
    assert not r.transition_events() and not r.state_changes() and not r.learning_events()
    return dict(counts=counts,reports=reports,events=trace,open_states=open_states,
                hash=sha256(passage.encode()).hexdigest(),replayed=True,withdrawn=True)


def review(previous,current):
    """Pair by raw locations, keeping all earlier negatives in the denominator."""
    old = previous['stories']
    comparisons,recuts = [],[]
    for sid,story in current['stories'].items():
        assert old[sid]['hash']==story['hash']
        earlier = {tuple(map(tuple,e['spans'])):e for e in old[sid]['events']}
        now = {e['spans']:e for e in story['events']}
        assert len(earlier)==len(old[sid]['events']) and len(now)==len(story['events'])
        for spans in sorted(earlier.keys()|now.keys()):
            a,b = earlier.get(spans,{}),now.get(spans,{})
            if a and b:
                assert a['target']==list(b['target'])
                if a['actual']!=b['actual']:
                    recuts.append([sid,spans,a['actual'],b['actual']])
                if a['preference']=='write':
                    assert a['actual']==b['actual']
            comparisons.append([sid,spans,a.get('preference'),b.get('preference')])
    assert len(previous['assignments'])==len(current['assignments'])
    predictions = 0
    for a,b in zip(previous['assignments'],current['assignments']):
        assert a[0]==b[0]
        predictions += a[1]!=b[1]
    return dict(events=comparisons,changed_projections=predictions,changed_measurements=recuts)


def audit():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    previous = snapshot('partial/cold.json')
    baseline = json.loads((HERE/'change'/'audit.json').read_text())
    result = {}
    for name in protocol['independent']:
        assert digest(BASE/name)==protocol['sha256'][name]
        counts,measurements = Counter(),Counter()
        stories,assignments = {},[]
        for i,(sid,story,question,gold) in enumerate(cases(BASE/name)):
            if sid not in stories:
                stories[sid] = source(story,protocol["budget"],protocol["noise"])
                measurements.update(stories[sid]['counts'])
            item = stories[sid]
            assert item['hash']==sha256(story.encode()).hexdigest()
            prompt = story+'\n'+question
            r = Reader(seed=(),budget=protocol['budget'],observation_noise=protocol['noise'])
            prior = r.journal()
            p = r.ask(prompt)
            assert p.validation==validate(r.snapshot(),p.request,p.solution,p.binding)
            with ExitStack() as stack:
                stack.enter_context(patch.object(transitions,'align',return_value=()))
                stack.enter_context(patch.object(transitions,'project',return_value=None))
                off = r.ask(prompt)
            assert prior==r.journal()
            row = previous['panels'][name]['active'].get(str(i),{})
            assert (off.best,off.estimate)==(row.get('answer'),row.get('estimate'))
            changed = projection(p)!=projection(off)
            used = bool(p.validation.reconstruction and p.validation.reconstruction[2])
            truth = set(map(normalize,gold))
            correct = p.best is not None and normalize(p.best) in truth
            counts.update(questions=1,determinate=bool(gold),answered=p.best is not None,
                          candidates=bool(p.solution.bindings),exact=correct,
                          story_with_write=bool(item['counts']['write']),
                          story_with_trial=bool(item['events']),event_path=used,
                          distribution_changed=changed,answer_changed=off.best!=p.best,
                          estimate_changed=p.estimate!=off.estimate,
                          gained=correct and off.best!=p.best,
                          lost=off.best is not None and normalize(off.best) in truth and not correct)
            assignments.append([sid,signature(p),changed,used,p.best,p.estimate,correct])
        result[name] = dict(counts=counts,measurements=measurements,stories=stories,
                            assignments=assignments)
        result[name]['paired'] = review(baseline[name],result[name])
    assert sum(len(panel['assignments']) for panel in result.values())==504
    assert sum(len(panel['stories']) for panel in result.values())==116
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    output = json.dumps(audit(),sort_keys=True,separators=(',',':'),allow_nan=False)
    if sys.argv[1:]==['--verify']:
        assert json.loads(output)==snapshot('identity/audit.json')
        print('Replayed source prefixes, journals and paired projections on 504 questions.')
    else:
        print(output)
