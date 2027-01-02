"""Audit the empty reader, retaining both the denominator and conditional ranks."""
from collections import Counter
from math import log
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import boundaries, facade, induction, learning, validation
from .role_snapshots import expected as snapshot
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .diagnostics import code

DIR = HERE/'partial'


def without_transfer(reader, text):
    # Preserve ordinary role binding and the full source chart. Remove only
    # transfer by pair/path equations and anonymous within-passage updates.
    with patch.object(induction,'correspondences',return_value=()), \
         patch.object(learning,'inline_contrast',return_value=()):
        return reader.ask(text).best


def rank(p):
    witnesses = p.validation.replay_trace
    return dict(revision=p.revision, roots=sorted(p.observation_roots),
                spans=[[edge.address.start,edge.address.end] for edge,_,_ in witnesses],
                alternatives=[(i,b.value,b.weight,b.missing)
                              for i,b in enumerate(p.solution.bindings,1)],
                gaps=p.validation.open_dependencies, answer=p.best,
                events=bool(p.validation.reconstruction and p.validation.reconstruction[2]))


def discovery(exp):
    inventory = induction.group(exp.relations)
    distinct = {cue:list({row.pair:row for row in rows}.values()) for cue,rows in inventory.items()}
    paths = induction.group(induction.joins(distinct))
    equations = list(induction.correspondences({**inventory,**paths}))
    return dict(stories=1,observations=len(exp.attestations),binary_cuts=len(exp.relations),
                repeated_cues=sum(induction.contrasts(rows) for rows in inventory.values()),
                equations=len(equations),path_equations=sum(src in paths for src,_,_,_ in equations),
                stories_with_equations=bool(equations),event_sites=len(exp.pages),
                stories_with_sites=bool(exp.pages),outcome_candidates=len(exp.observed))


def persistence(story, exp, forecasts, sid):
    # Never feed these diagnostic journals into either evaluation arm.
    r = facade.Reader(seed=())
    r.ingest(story,root='source',family='source')
    replay = facade.Reader.replay(r.journal())
    assert r.semantic_snapshot() == replay.semantic_snapshot()
    events = r.boundary_events()
    assert events == replay.boundary_events()
    assert [(t.domain,t.width,t.mass) for t in events] == [
        (t.domain,t.width,t.mass) for t in exp.boundaries]
    tested = 0
    for t in events:
        if not t.inputs:
            continue
        tested += 1
        start = t.origin.address
        end = t.measurement.address
        assert start.end <= end.start
        assert all(e.address.end <= start.start for e in t.inputs)
        # Reproduce the forecast using only observations available before
        # this occurrence. No use of its reappearance in the history.
        prior = [u for u in events if u.measurement.address.end <= start.start
                 and (u.cue,u.port) == (t.cue,t.port)]
        _,weights,inputs = boundaries._forecast(t.origin,t.domain,prior,.1)
        assert tuple(inputs) == t.inputs and t.mass == weights[t.actual]
        assert t.prediction == learning._winner(weights)
        assert not boundaries._forecast(t.origin,t.domain,(),.1)
        forecasts.append(dict(story=sid,role=t.port,cue=t.cue,
                         origin=[start.start,start.end],outcome=[end.start,end.end],
                         inputs=[[e.address.start,e.address.end] for e in inputs],
                         domain=len(t.domain),observed_width=t.width,
                         predicted_width=t.domain.index(t.prediction)+1 if t.prediction else None,
                         mass=t.mass,log_gain=log(t.mass*len(t.domain))))
    effects = r.learning_events()
    count = len(events)
    r.retract('source')
    assert not r.boundary_events() and not r.learning_events()
    return dict(replayed_sources=1,learning_events=len(effects),
                indirect_updates=sum(bool(e.indirect) for e in effects),
                indirect_candidates=len(exp.indirect),boundaries=count,
                stories_with_boundaries=int(bool(count)),stories_with_forecasts=int(bool(tested)),
                trials=replay.trials_for('source'))


def projection(p):
    return (p.best,p.estimate,tuple((b.value,b.weight) for b in p.solution.bindings))


def audit():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    recorded = snapshot('partial/cold.json')
    original = snapshot('discovery/cold.json')
    assert recorded['journal_unchanged'] and not recorded['items']
    methods = (induction.partitions,induction.parallels,induction.Frontier.environments,
               induction.joins,induction.correspondences,induction.project,induction.solve,
               learning.inline_contrast,facade._bind,validation.validate,learning.predictive,
               induction.Frontier._align,induction.Frontier.indirect_outcomes,
               boundaries.observe,boundaries._forecast,boundaries.align,boundaries.project)
    out = dict(code={f.__qualname__:code(f) for f in methods}, panels={}, illustrations={})
    for name in protocol['independent']:
        assert digest(BASE/name) == protocol['sha256'][name]
        panel = recorded['panels'][name]
        counts, changes, traces = Counter(), {}, {}
        seen, source = set(), Counter()
        forecasts = []
        assignments = []
        for i,(sid,story,q,answers) in enumerate(cases(BASE/name)):
            # Even caches and snapshots are fresh across questions.
            r = facade.Reader(seed=(),observation_noise=protocol['noise'],budget=protocol['budget'])
            prior = r.journal()
            if sid not in seen:
                exp = r.snapshot().analyze(story)
                source.update(discovery(exp))
                source.update(persistence(story,exp,forecasts,sid))
                seen.add(sid)
            prompt = story+'\n'+q
            p = r.ask(prompt)
            assert p.validation == validation.validate(r.snapshot(),p.request,p.solution,p.binding)
            with patch.object(boundaries,'observe',return_value=()), \
                 patch.object(induction.Frontier,'indirect_outcomes',return_value=()):
                off = r.ask(prompt)
            previous = original['panels'][name]['active'].get(str(i),{})
            assert (off.best,off.estimate) == (previous.get('answer'),previous.get('estimate'))
            with patch.object(boundaries,'_forecast',return_value=None):
                local = r.ask(prompt)
            ablated = off.best
            changed = projection(off)!=projection(p)
            transferred = projection(local)!=projection(p)
            counts['changed_distribution'] += changed
            counts['earlier_transfer'] += transferred
            counts['changed_estimate'] += off.estimate != p.estimate
            counts['new_candidates'] += bool(p.solution.bindings) and not off.solution.bindings
            assignments.append((sid,int(changed),int(transferred),int(ablated!=p.best)))
            assert prior == r.journal()
            counts['all'] += 1
            counts['determinate'] += bool(answers)
            counts['candidates'] += bool(p.solution.bindings)
            counts['answered'] += p.best is not None
            gold = {normalize(v) for v in answers}
            counts['exact'] += p.best is not None and normalize(p.best) in gold
            counts['contains_gold'] += any(normalize(b.value) in gold for b in p.solution.bindings)
            counts['direct_exact'] += ablated is not None and normalize(ablated) in gold
            counts['previous_contains_gold'] += any(normalize(b.value) in gold for b in off.solution.bindings)
            counts['helped'] += ablated!=p.best and p.best is not None and normalize(p.best) in gold
            counts['harmed'] += ablated!=p.best and ablated is not None and normalize(ablated) in gold
            if ablated != p.best:
                changes[i] = (ablated,p.best)
            if p.best is None and p.estimate is not None:
                counts['additional_estimates'] += 1
                counts['additional_exact'] += normalize(p.estimate) in gold
            active = panel['active'].get(str(i),{})
            assert (p.best,p.estimate) == (active.get('answer'),active.get('estimate'))
            if p.solution.bindings:
                traces[i] = dict(story=sid,question_sha256=sha256(q.encode()).hexdigest(),**rank(p))
        for k in ('exact','answered','candidates'):
            assert panel['scores'][k] == counts[k]
        assert len(panel['status']) == counts['all']
        out['panels'][name] = dict(counts=counts,source=source,changed=changes,traces=traces,
                                   forecasts=forecasts,assignments=assignments)
    assert sum(p['counts']['all'] for p in out['panels'].values()) == 504
    for d in json.loads((HERE/'discovery'/'illustrations.json').read_text()):
        r = facade.Reader(seed=())
        prompt = d['story']+'\n'+d['question']
        result = r.ask(prompt)
        ablated = without_transfer(r,prompt)
        assert result.best == d['answer'] and ablated is None
        out['illustrations'][d['kind']] = dict(without_transfer=ablated,**rank(result))
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    result = json.dumps(audit(),indent=2,sort_keys=True,allow_nan=False)
    if sys.argv[1:] == ['--verify']:
        assert json.loads(result) == snapshot('partial/audit.json')
        print('Verified 504 cold starts, transfer ablations and source traces.')
    else:
        print(result)
