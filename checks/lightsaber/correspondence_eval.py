"""Compare each earlier decision at the same addresses. Count abstentions explicitly."""
from collections import Counter, defaultdict
import json

from cemm_lightsaber import recurrence as m
from cemm_lightsaber.facade import Reader
from .change_eval import span
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .experiments.position import controls

DIR = HERE/'correspondence'


def address(row):
    a,b,post,inputs,_,_,offset,flank,*_ = row
    return a,b,tuple(post),tuple(map(tuple,inputs)),offset,tuple(flank)


def classify(row):
    if not row:
        return 'absent'
    if not row[-4]:
        return 'open'
    if row[-1]:
        return 'hit'
    return 'value' if row[-3] else 'frame'


def metrics(counts,word,actual,novel,baselines):
    counts['cases'] += 1
    hits = []
    for kind,values in baselines.items():
        hit = bool(actual and normalize(actual) in values)
        counts[kind] += hit
        hits.append(hit)
    correct = bool(word and actual and normalize(word)==normalize(actual))
    counts['reader'] += correct
    counts['any_position'] += any(hits)
    counts['exclusive'] += correct and novel and not any(hits)


def score(rows,edges,counts):
    for row in rows:
        a,b,_,inputs,offset,flank = address(row)
        if row[4]=='field':
            continue
        earlier = [edges[s] for s in inputs]
        examples = []
        for x,y in zip(earlier,earlier[1:]):
            if m._consecutive(x,y):
                value = m._observe(y,offset,flank)
                examples.append((m._words(x),normalize(value) if value else None))
        positional = controls(m._words(edges[a,b]),examples)
        word,actual,fresh,hit = row[-4:]
        metrics(counts['all'],word,actual,fresh,positional)
        if word:
            metrics(counts['preferred'],word,actual,fresh,positional)


def opportunity(edges):
    """Retrospective upper bound for the current exact channel representation.

    Relax ranking and ambiguity. Even allow any unique fresh argument on
    the target. Future reports are read only in this diagnostic.
    """
    counts = Counter()
    history = list(m._pairs(edges,'f'))
    for j,episode in enumerate(history):
        action = m._words(episode.action)
        for ep in history[:j]:
            if ep.report.address.end>episode.action.address.start:
                continue
            source,report = m._words(ep.action),m._words(ep.report)
            if set(source).isdisjoint(action):
                continue
            for i,token in enumerate(source):
                port = m._port(ep,i) if source.count(token)==1 else None
                if not port:
                    continue
                answer = m._observe(episode.report,*port)
                if not answer:
                    continue
                term = answer.casefold()
                if term in source+report or action.count(term)!=1:
                    continue
                pos = action.index(term)
                baseline = controls(action,[(source,token)])
                copied = any(term in values for values in baseline.values())
                widths = [len(c) for c in m._runs(source,action,i,pos)]
                label = ('none' if not widths else 'single' if max(widths)==1 else 'ordered')
                counts[label+('_position' if copied else '_exclusive')] += 1
    return counts


def cross(edges,history,options):
    """Give baselines the same channel even on added prior-document calls."""
    local = set()
    results = {}
    for n in range(min(2,len(history))+1):
        prior = [ep for batch in history[-n:] for ep in batch] if n else []
        trace = m.observe(edges,*options,earlier=prior)
        row = Counter(stories=1,field_trials=0,field_calls=0,field_hits=0)
        for t in trace.trials:
            f = t.forecast
            if f.field:
                row.update(field_trials=1,field_calls=f.prediction is not None,field_hits=t.correct)
                continue
            if not f.prediction:
                continue
            key = span(f.action),f.field,f.site.targets,f.offset,f.frame,normalize(f.prediction)
            if n and (key in local or all(e.owner==f.action.owner for e in f.inputs)):
                continue
            if not n:
                local.add(key)
            examples = []
            for a,b in zip(f.inputs,f.inputs[1:]):
                if m._consecutive(a,b):
                    v = m._observe(b,f.offset,f.frame)
                    examples.append((m._words(a),normalize(v) if v else None))
            methods = controls(m._words(f.action),examples)
            novel = not any(normalize(f.prediction) in m._words(e) for e in f.inputs)
            metrics(row,f.prediction,t.actual,novel,methods)
            row['pairs'] += bool(f.partner)
            row['pair_hits'] += t.pair_correct
        results[n] = row
    return results


def compare():
    cfg = json.loads((PANEL/'protocol.json').read_text())
    old = json.loads((HERE/'recurrence/audit.json').read_text())
    new = json.loads((DIR/'audit.json').read_text())
    totals = defaultdict(Counter)
    controls_by_exposure = defaultdict(Counter)
    by_story = {}
    for name in cfg['independent']:
        assert digest(BASE/name)==cfg['sha256'][name]
        before,after = old[name],new[name]
        assert len(before['assignments'])==len(after['assignments'])
        totals['questions'].update(after['questions'])
        for a,b in zip(before['assignments'],after['assignments']):
            assert a[0]==b[0]
            totals['questions']['different_from_previous'] += a[1]!=b[1]
        history = []
        for sid,story in dict((i,s) for i,s,*_ in cases(BASE/name)).items():
            r = Reader(seed=(),budget=cfg['budget'],observation_noise=cfg['noise'])
            r.ingest(story,root=sid,family=sid)
            edges = r.snapshot().views['attestations']
            indexed = {span(e):e for e in edges}
            rows = [p['stories'][sid]['rows'] for p in (before,after)]
            for condition,records in zip(('previous','current'),rows):
                stats = defaultdict(Counter)
                score(records,indexed,stats)
                for key,values in stats.items():
                    totals[condition+'_'+key].update(values)
            a,b = [{address(row):row for row in records} for records in rows]
            assert len(a)==len(rows[0]) and len(b)==len(rows[1])
            changes = Counter()
            for key in a.keys()|b.keys():
                if key in a and key in b:
                    assert a[key][-3]==b[key][-3]
                changes[classify(a.get(key))+'_to_'+classify(b.get(key))] += 1
            totals['paired'].update(changes)
            by_story[sid] = changes
            totals['opportunities'].update(opportunity(edges))
            for n,c in cross(edges,history,(cfg['budget'],cfg['noise'])).items():
                controls_by_exposure[n].update(c)
            history.append(tuple(m._pairs(edges,sid)))
    assert totals['questions']['questions']==504 and len(by_story)==116
    return dict(totals=totals,by_story=by_story,exposure=controls_by_exposure)


if __name__=='__main__':
    import sys
    if not __debug__:
        raise RuntimeError('Enable assertions')
    output = json.dumps(compare(),sort_keys=True,indent=2)
    if sys.argv[1:]==['--verify']:
        assert json.loads(output)==json.loads((DIR/'paired.json').read_text())
        print('Verified paired traces, positional controls and opportunity counts.')
    else:
        print(output)
