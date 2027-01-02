"""Paired reading with real prior stories, in recorded order with no QA in memory.

Run every cold probe. Use the previous one or two documents of the same
panel when they exist, restarting at each boundary. Never wrap the history.
"""
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
import sys

from cemm_lightsaber import induction, roles
from cemm_lightsaber.facade import Reader
from .composition_eval import BASE, HERE, PANEL, cases, digest, normalize
from .roles_eval import outcome


def audit():
    config = json.loads((PANEL/'protocol.json').read_text())
    counts = [Counter() for _ in range(3)]
    rows,changes = [],[]
    methods = json.loads((HERE/'roles/positions.json').read_text())
    controls = {(name,i):tuple(pred.values()) for name,i,_,_,pred in methods['opportunities']}
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        past = []
        i = 0
        for sid,items in groupby(cases(BASE/name),key=lambda t:t[0]):
            group = list(items)
            story = group[0][1]
            cold = []
            for n,total in enumerate(counts):
                if n>len(past):
                    break
                r = Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
                roots = set()
                for doc in past[len(past)-n:]:
                    key = induction.source_id(doc)
                    assert doc!=story and key not in roots
                    r.ingest(doc,root=key,family=key)
                    roots.add(key)
                journal = r.journal()
                chart = r.role_preview(story)
                inherited = [b for b in chart.implicit if b.assignment and
                             any(e.address.document in roots for e in b.dependencies)]
                equations = [p for p in chart.alignments if
                             any(e.address.document in roots for e in p.row.dependencies)]
                total.update(stories=1,with_prior_assignment=bool(inherited),
                             with_prior_equation=bool(equations))
                for j,(_,src,q,answers) in enumerate(group):
                    assert src==story
                    p = outcome(r,story+'\n'+q)
                    if not n:
                        cold.append((p.best,p.estimate))
                    before,estimate = cold[j]
                    gold = set(map(normalize,answers))
                    def hit(v):
                        return v is not None and normalize(v) in gold
                    learned = bool(roots.intersection(p.observation_roots))
                    role = any(isinstance(o.row,roles.Binding) and o.answer==p.best
                               and any(e.address.document in roots for e in o.row.dependencies)
                               for o in getattr(p.solution.interpretation,'options',()))
                    gain = hit(p.best) and not hit(before)
                    survives = gain and learned and role and not any(
                        map(hit,controls.get((name,i+j),())))
                    total.update(questions=1,determinate=bool(gold),exact=hit(p.best),
                                 answers=p.best is not None,wrong=p.best is not None and not hit(p.best),
                                 candidates=bool(p.solution.bindings),foil_errors=not gold and p.best is not None,
                                 cold_exact=hit(before),lost=hit(before) and not hit(p.best),gain=gain,
                                 changed=before!=p.best,changed_estimate=estimate!=p.estimate,
                                 prior_supported=learned,prior_role_gain=gain and learned and role,
                                 beyond_local=survives)
                    rows.append([name,sid,i+j,n,sha256(q.encode()).hexdigest(),p.best,p.estimate,
                                 int(hit(p.best)),int(learned),int(role)])
                    if (before,estimate)!=(p.best,p.estimate):
                        changes.append([name,sid,i+j,n,before,p.best,estimate,p.estimate,
                                        sorted(p.observation_roots),p.validation.open_dependencies])
                assert journal==r.journal()
            past.append(story)
            i += len(group)
    assert [c['questions'] for c in counts]==[504,491,478]
    return dict(scores=counts,changes=changes,
                rows_sha256=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest())


def sites():
    """Resolve aggregate nonzero sites against the stored reader, before any question."""
    config = json.loads((PANEL/'protocol.json').read_text())
    records = json.loads((HERE/'context/trace.json').read_text())['records']
    rows = []
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        stories = dict((sid,story) for sid,story,_,_ in cases(BASE/name))
        for panel,sid,counts in records:
            if panel!=name:
                continue
            i = list(stories).index(sid)
            for n,values in enumerate(counts):
                if not n or not values[1]:
                    continue
                r = Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
                roots = set()
                for source in list(stories.values())[i-n:i]:
                    root = induction.source_id(source)
                    r.ingest(source,root=root,family=root)
                    roots.add(root)
                buckets = Counter()
                for b in r.role_preview(stories[sid]).implicit:
                    if not b.source_cut or not any(e.address.document in roots for e in b.dependencies):
                        continue
                    def addr(e):
                        a = e.address
                        return (a.document,a.start,a.end)
                    buckets[addr(b.witness),b.cue,b.open_roles,tuple(map(addr,b.dependencies))]+=1
                assert sum(buckets.values())==values[1]
                for (site,cue,gaps,evidence),alternatives in buckets.items():
                    rows.append(dict(panel=name,story=sid,prior_stories=n,site=site,cue=cue,
                                     gaps=gaps,evidence=evidence,alternatives=alternatives))
    return rows


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    inspect = '--sites' in sys.argv
    text = json.dumps(sites() if inspect else audit(),indent=1,sort_keys=True,allow_nan=False)
    if '--verify' in sys.argv:
        path = 'sites.json' if inspect else 'exposure.json'
        assert json.loads(text)==json.loads((HERE/('revision' if inspect else 'context')/path).read_text())
        print('Verified role sites.' if inspect else 'Verified all paired prior-story comparisons.')
    else:
        print(text)
