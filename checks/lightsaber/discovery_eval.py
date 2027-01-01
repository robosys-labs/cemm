"""Audit the empty reader, retaining both the denominator and conditional ranks."""
from collections import Counter
from hashlib import sha256
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import facade, induction, learning, validation
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .diagnostics import code

DIR = HERE/'discovery'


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


def persistence(story):
    # Never feed these diagnostic journals into either evaluation arm.
    r = facade.Reader(seed=())
    r.ingest(story,root='source',family='source')
    replay = facade.Reader.replay(r.journal())
    assert r.semantic_snapshot() == replay.semantic_snapshot()
    return dict(replayed_sources=1,learning_events=len(r.learning_events()),
                trials=r.trials_for('source'))


def audit():
    protocol = json.loads((PANEL/'protocol.json').read_text())
    recorded = json.loads((DIR/'cold.json').read_text())
    assert recorded['journal_unchanged'] and not recorded['items']
    methods = (induction.partitions,induction.parallels,induction.Frontier.environments,
               induction.joins,induction.correspondences,induction.project,induction.solve,
               learning.inline_contrast,facade._bind,validation.validate)
    out = dict(code={f.__qualname__:code(f) for f in methods}, panels={}, illustrations={})
    for name in protocol['independent']:
        assert digest(BASE/name) == protocol['sha256'][name]
        panel = recorded['panels'][name]
        counts, changes, traces = Counter(), {}, {}
        seen, source = set(), Counter()
        for i,(sid,story,q,answers) in enumerate(cases(BASE/name)):
            # Even caches and snapshots are fresh across questions.
            r = facade.Reader(seed=(),observation_noise=protocol['noise'],budget=protocol['budget'])
            prior = r.journal()
            if sid not in seen:
                source.update(discovery(r.snapshot().analyze(story)))
                source.update(persistence(story))
                seen.add(sid)
            prompt = story+'\n'+q
            p = r.ask(prompt)
            assert p.validation == validation.validate(r.snapshot(),p.request,p.solution,p.binding)
            ablated = without_transfer(r,prompt)
            assert prior == r.journal()
            counts['all'] += 1
            counts['determinate'] += bool(answers)
            counts['candidates'] += bool(p.solution.bindings)
            counts['answered'] += p.best is not None
            gold = {normalize(v) for v in answers}
            counts['exact'] += p.best is not None and normalize(p.best) in gold
            counts['contains_gold'] += any(normalize(b.value) in gold for b in p.solution.bindings)
            counts['direct_exact'] += ablated is not None and normalize(ablated) in gold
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
        out['panels'][name] = dict(counts=counts,source=source,changed=changes,traces=traces)
    assert sum(p['counts']['all'] for p in out['panels'].values()) == 504
    for d in json.loads((DIR/'illustrations.json').read_text()):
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
        assert json.loads(result) == json.loads((DIR/'audit.json').read_text())
        print('Verified 504 cold starts, transfer ablations and source traces.')
    else:
        print(result)
