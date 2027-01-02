"""Forecast from earlier observations only, then independently pair every question."""
from collections import Counter
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import recurrence
from cemm_lightsaber.facade import Reader
from cemm_lightsaber.validation import validate
from .change_eval import signature, span
from .role_snapshots import expected as snapshot
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .discovery_eval import projection

DIR = HERE/'recurrence'


def frozen(f):
    return (span(f.action),span(f.origin) if f.origin else (),f.field,f.offset,
            f.frame,f.site.block,f.site.arguments,f.site.targets,f.site.before,
            f.gain,f.structural,tuple(map(span,f.inputs)),f.outputs,f.prior,f.prediction)


def source(story,options):
    r = Reader(seed=(),**options)
    r.ingest(story,root='r',family='f')
    cfg = options['budget'],options['observation_noise']
    edges = r.snapshot().views['attestations']
    trace = recurrence.observe(edges,*cfg,family='f')
    again = Reader.replay(r.journal())
    assert again.semantic_snapshot()==r.semantic_snapshot()
    assert again.event_transfers()==trace.trials==r.event_transfers()
    counts = Counter(stories=1,windows=len(edges),pending=len(trace.pending),
                     incomplete=len(trace.incomplete),trials=len(trace.trials))
    rows,prefixes = [],{}
    for t in trace.trials:
        f = t.forecast
        start,end = span(f.action)
        assert f.inputs and max(span(e)[1] for e in f.inputs)<=start
        assert end<=span(t.report)[0]
        if end not in prefixes:
            fresh = Reader(seed=(),**options)
            prefixes[end] = {frozen(u) for u in fresh.event_forecasts(story[:end])}
        assert frozen(f) in prefixes[end],(start,end,story[:end])
        # Keep the new event and its own pre-state. Remove the earlier
        # examples only. The report and all questions are still absent.
        stripped = (f.origin,f.action) if f.origin else (f.action,)
        assert not recurrence.observe(stripped,*cfg).pending
        kind = 'field' if f.field else 'role' if f.gain>=0 else 'weak'
        name = kind+'_'
        counts[name+'trials'] += 1
        counts[name+'observed'] += t.actual is not None
        counts[name+'updated'] += t.updated!=f.prior
        counts[name+'abstentions'] += f.prediction is None
        fresh = False
        if f.prediction is not None:
            fresh = not any(normalize(f.prediction) in recurrence._words(e) for e in f.inputs)
            counts[name+'calls'] += 1
            counts[name+'novel'] += fresh
            counts[name+'hits'] += t.correct
            counts[name+'misses'] += not t.correct
            counts[name+'novel_hits'] += t.correct and fresh
            for side,pos in [('first',0),('last',-1)]:
                counts[name+side+'_hits'] += bool(t.actual and
                    normalize(t.actual)==recurrence._words(f.action)[pos])
        rows.append([start,end,span(t.report),list(map(span,f.inputs)),kind,f.gain,
                     f.offset,f.frame,f.prediction,t.actual,fresh,t.correct])
    counts['unique_prefixes'] = len(prefixes)
    counts['stories_with_novel_role_hit'] = int(counts['role_novel_hits']>0)
    counts['stories_with_novel_field_hit'] = int(counts['field_novel_hits']>0)
    r.retract('r')
    assert not r.event_transfers() and not r.snapshot().views['attestations']
    return dict(counts=counts,rows=rows,hash=sha256(story.encode()).hexdigest(),
                pending=[[span(f.action),f.field,f.gain,f.prediction] for f in trace.pending])


def audit():
    settings = json.loads((PANEL/'protocol.json').read_text())
    for file,expected in settings['sha256'].items():
        assert digest(BASE/file)==expected
    previous = snapshot('identity/audit.json')
    options = dict(budget=settings['budget'],observation_noise=settings['noise'])
    results = {}
    for name in settings['independent']:
        stories,assignments = {},[]
        qcounts,measurements = Counter(),Counter()
        for i,(sid,story,question,gold) in enumerate(cases(BASE/name)):
            if sid not in stories:
                stories[sid] = source(story,options)
                measurements.update(stories[sid]['counts'])
            item = stories[sid]
            assert item['hash']==previous[name]['stories'][sid]['hash']==sha256(story.encode()).hexdigest()
            r = Reader(seed=(),**options)
            prompt = story+'\n'+question
            journal = r.journal()
            p = r.ask(prompt)
            assert p.validation==validate(r.snapshot(),p.request,p.solution,p.binding)
            with patch.object(recurrence,'project',return_value=None):
                off = r.ask(prompt)
                assert off.validation==validate(r.snapshot(),off.request,off.solution,off.binding)
            assert journal==r.journal()
            assert previous[name]['assignments'][i][:2]==[sid,signature(off)]
            # Labels enter only after both predictions have been frozen.
            gold = set(map(normalize,gold))
            hit = p.best is not None and normalize(p.best) in gold
            prior = off.best is not None and normalize(off.best) in gold
            used = ('recurrence',) in p.validation.open_dependencies
            changed = projection(p)!=projection(off)
            qcounts.update(questions=1,determinate=bool(gold),candidate=bool(p.solution.bindings),
                           answered=p.best is not None,exact=hit,prior_exact=prior,
                           changed_distribution=changed,changed_estimate=off.estimate!=p.estimate,
                           changed_answer=off.best!=p.best,gained=hit and not prior,lost=prior and not hit,
                           event_projection=used,event_answers=used and p.best is not None,
                           exact_event_answers=used and hit,foil_answers=not gold and p.best is not None,
                           role_hit_in_story=bool(item['counts']['role_novel_hits']),
                           field_hit_in_story=bool(item['counts']['field_novel_hits']))
            assignments.append([sid,signature(p),used,changed,p.estimate,p.best,hit])
        results[name] = dict(questions=qcounts,measurements=measurements,
                             stories=stories,assignments=assignments)
    assert sum(len(p['stories']) for p in results.values())==116
    assert sum(len(p['assignments']) for p in results.values())==504
    return results


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    output = json.dumps(audit(),sort_keys=True,allow_nan=False,separators=(',',':'))
    if sys.argv[1:]==['--verify']:
        # The original predictions remain the denominator for the paired audit.
        assert digest(DIR/'audit.json')=='b266c780755b3f6ebf777847ef49bfc4868b4b52b590d88ef14f67ff2c1dfa6c'
        assert json.loads(output)==snapshot('correspondence/audit.json')
        print('Verified prior-only forecasts and all paired questions.')
    else:
        print(output)
