"""Compare the releases and isolate substring retrieval on every frozen question.

To reproduce before.json run this file by absolute path with the previous
checkout on PYTHONPATH and --before. Both versions use identical input bytes.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import runpy
import sys

from cemm_lightsaber import induction
from cemm_lightsaber.facade import Reader
from checks.lightsaber.composition_eval import cases, digest, normalize
from checks.lightsaber.role_trace import record, extent
from checks.lightsaber.roles_eval import outcome

HERE = Path(__file__).resolve().parent
DIR = HERE/'context'
BASE = HERE.parents[1]


def interior_copy(exp,question):
    """No evidence from another sentence. Copy the interval between two
    anchors. Allow one differing word in the retained prefix or suffix.
    Prefer more shared words and then the longer context. Abstain on ties.
    """
    from cemm_lightsaber.engine import units
    query = question[:tuple(units(question))[-1][1]].casefold().split()
    spans = defaultdict(set)
    for edge in exp.attestations:
        raw = [w for w,_,_ in edge.value]
        words = [w.casefold() for w in raw]
        if not words or words[0] not in query or words[-1] not in query:
            continue
        for a in range(1,len(raw)-1):
            for b in range(a+1,len(raw)):
                fixed = words[:a]+words[b:]
                n = len(fixed)
                for start in range(len(query)-n+1):
                    view = query[start:start+n]
                    if view[0]!=fixed[0] or view[-1]!=fixed[-1]:
                        continue
                    errors = sum(x!=y for x,y in zip(view,fixed))
                    if errors<=1:
                        spans[n-errors,n].add(' '.join(raw[a:b]))
    return sorted(spans[max(spans)]) if spans else []


def trace(config,history,story,q):
    r = Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
    text = story+'\n'+q
    root = None
    if history:
        root = induction.source_id(history[-1])
        r.ingest(history[-1],root=root,family=root)
    cut = r.journal()
    p = outcome(r,text)
    assert cut==r.journal()
    result = record(p)
    result['ports'] = [[extent(a) for a in getattr(o.row,'ports',())]
                       for o in getattr(p.solution.interpretation,'options',())]
    if root:
        r.retract(root)
        result['withdrawn'] = record(outcome(r,text))
        assert record(outcome(Reader.replay(cut),text))==record(p)
    return result


def measure(before):
    config = json.loads((HERE/'composition/protocol.json').read_text())
    revisions = runpy.run_path(str(HERE/'role_snapshots.py'))
    panels = [revisions[k]('partial/cold.json')['panels'] for k in ('revision','expected')]
    counts = Counter()
    diffs = []
    r = Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        history = {}
        for i,(sid,story,q,keys) in enumerate(cases(BASE/name)):
            if sid not in history:
                exp = r.snapshot().analyze(story)
                history[sid] = story
            assert history[sid]==story
            old,new = (p[name]['active'].get(str(i),{}) for p in panels)
            choices = interior_copy(exp,q)
            copied = choices[0] if len(choices)==1 else None
            gold = set(map(normalize,keys))
            def hit(v):
                return v is not None and normalize(v) in gold
            a,b = old.get('estimate'),new.get('estimate')
            counts.update(questions=1,was_exact=hit(a),now_exact=hit(b),
                          old_estimates=a is not None,new_estimates=b is not None,
                          changed=a!=b,gain=hit(b) and not hit(a),loss=hit(a) and not hit(b),
                          foil_added=not gold and a is None and b is not None,
                          copy_attempts=copied is not None,copy_exact=hit(copied),
                          copy_tied=len(choices)>1,copy_includes_exact=any(map(hit,choices)),
                          gain_outside_copy_set=hit(b) and not hit(a) and not any(map(hit,choices)),
                          changed_answers=old.get('answer')!=new.get('answer'))
            if old==new:
                continue
            cold = trace(config,[],story,q)
            ref = old if before else new
            assert (cold['answer'],cold['estimate'])==(ref.get('answer'),ref.get('estimate'))
            item = dict(panel=name,index=i,story=sid,cold=cold,copy=copied,copy_options=choices,
                        exact=hit(cold['estimate']),foil=not gold)
            if (hit(a)!=hit(b) or not gold) and len(history)>1:
                warm = trace(config,list(history.values())[:-1],story,q)
                assert warm['withdrawn']['estimate']==cold['estimate']
                item['prior_story'] = warm
            diffs.append(item)
    assert counts['questions']==504
    return dict(counts=counts,differences=diffs)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    before = '--before' in sys.argv
    text = json.dumps(measure(before),sort_keys=True,indent=1,allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(text)==json.loads((DIR/('before.json' if before else 'paired.json')).read_text())
        print('Verified 504 copy comparisons, changed estimates, withdrawal and replay.')
    else:
        print(text)
