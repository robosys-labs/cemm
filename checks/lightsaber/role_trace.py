"""Measure opportunities before inspecting the question or its labels."""
from collections import Counter
from itertools import chain, groupby
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import engine, facade, induction, roles, synthesis
from .composition_eval import BASE, PANEL, cases, digest, normalize
from .diagnostics import code
from .roles_eval import DIR, outcome, unlinked


def extent(a):
    return [a.document,a.start,a.end]


def record(p):
    return dict(revision=p.revision,owner=p.request.owner,roots=sorted(p.observation_roots),
                answer=p.best,estimate=p.estimate,unresolved=p.validation.open_dependencies,
                ranks=[[i,b.value,b.weight,b.missing] for i,b in enumerate(p.solution.bindings,1)],
                witnesses=[extent(e.address) for e,_,_ in p.validation.replay_trace])


def inspect_case(story,q):
    r = facade.Reader(seed=())
    text = story+'\n'+q
    with unlinked():
        prior = outcome(r,text)
    current = outcome(r,text)
    bindings = []
    for option in getattr(current.solution.interpretation,'options',()):
        row = option.row
        if isinstance(row,roles.Binding):
            bindings.append(dict(ports=list(map(extent,row.ports)),cue=row.cue,
                                 hole=option.port,arguments=row.arguments,
                                 implicit=row.implicit,gaps=option.missing))
    exposure = r.snapshot().analyze(story)
    terms = {term for row in exposure.relations for term in row.pair}
    words = q[:tuple(engine.units(q))[-1][1]].casefold().split()
    return dict(before=record(prior),after=record(current),roles=bindings,
                bound_query_ends=[words[i] in terms for i in (0,-1)])


def omitted():
    d = json.loads((DIR/'atomic.json').read_text())
    r = facade.Reader(seed=())
    prompt = d['missing']+' '+d['missing_q']
    states = [record(outcome(r,prompt))]
    for i,document in enumerate(d['role_pairs']):
        r.ingest(document,root=str(i),family=str(i))
        states.append(record(outcome(r,prompt)))
    history = r.journal()
    r.retract('0')
    states.extend(record(outcome(reader,prompt)) for reader in (r,facade.Reader.replay(history)))
    value = d['inherited'][0]
    assert [s['estimate'] for s in states]==[None,None,value,None,value]
    assert all(s['answer'] is None for s in states)
    return states


def construction_counts(pool,budget,target):
    # One test per candidate pair, with the second test performed only
    # if the first clause varies. Observe both calls without changing them.
    contrasts = induction.contrasts
    tested = []
    def measure(rows):
        result = contrasts(rows)
        tested.append((len(rows),result))
        return result
    with patch.object(induction,'contrasts',measure):
        rows = [b for b in roles._constructions(pool,budget) if b.witness in target]
    groups = iter(tested)
    counts = Counter(templates=0,repeated=0,both_vary=0)
    for size,left in groups:
        counts.update(templates=1,repeated=size>1)
        if left:
            width,right = next(groups)
            assert size==width
            counts.update(both_vary=right)
    return rows,counts


def report():
    config = json.loads((PANEL/'protocol.json').read_text())
    audited = json.loads((DIR/'audit.json').read_text())
    notes = {
        engine.units:'A stop can truncate a compound role before any alignment.',
        induction.project:'Baseline partitions require complete opposite arguments for direct projection.',
        roles.Index.add:'The two source offsets must belong to distinct windows in the same scope.',
        roles._constructions:'Counts below isolate transfer of an omitted slot from detached spans.',
        roles._interrupted:'Separate speculative reattachment from learned constructions.',
        roles.extend:'The surviving request fragment must still match in order for direct narrowing.',
        synthesis._Frontier._paths:'No endpoint can use its own path as the second observation.',
        facade._question:'Pass competing bindings to the reader before solving.',
        induction.solve:'Witnesses and unresolved dependencies stay on each alternative.'}
    summary = [Counter() for _ in range(3)]
    records,details,misses = [],[],[]
    controls = json.loads((DIR/'positions.json').read_text())
    whole = {(name,i):answers['whole'] for name,i,_,_,answers in controls['opportunities']}
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        history = []
        index = 0
        panel = audited['panels'][name]
        for sid,items in groupby(cases(BASE/name),key=lambda item:item[0]):
            group = list(items)
            story = group[0][1]
            r = facade.Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
            s = r.snapshot()
            edges = roles._active(s,s.analyze(story))
            target = set(edges)
            history.append(edges)
            counts = []
            for n,totals in enumerate(summary):
                if n>=len(history):
                    break
                # Source-only opportunity ceiling. Include all of the current
                # passage, even observations after an omitted constituent.
                pool = list(chain.from_iterable(history[-n-1:]))
                hypotheses,stats = construction_counts(pool,s.budget,target)
                totals.update(stats)
                inherited = [b for b in hypotheses if any(e not in target for e in b.dependencies)]
                totals.update(stories=1,questions=len(group),proposals=len(hypotheses),
                              with_proposals=bool(hypotheses),from_previous=len(inherited))
                counts.append([len(hypotheses),len(inherited),*stats.values()])
            records.append([name,sid,counts])
            for _,_,q,keys in group:
                if str(index) in panel['changes'] or (panel['records'][index][2] is not None
                                                    and not panel['records'][index][4]):
                    details.append([name,index,sid,inspect_case(story,q)])
                if ((name,index) in whole and not panel['records'][index][4] and
                        normalize(whole[name,index]) in set(map(normalize,keys))):
                    misses.append([name,index,sid,inspect_case(story,q)])
                index += 1
        assert index==len(panel['records'])
    assert summary[0]['questions']==504 and len(records)==116
    return dict(summary=summary,records=records,changes_and_errors=details,omitted=omitted(),
                whole_phrase_only=misses,
                columns=['proposals','from_previous','templates','repeated','both_vary'],
                methods={f.__qualname__:dict(code(f),comment=note) for f,note in notes.items()})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    value = json.dumps(report(),sort_keys=True,indent=1,allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(value)==json.loads((DIR/'trace.json').read_text())
        print('Verified omitted-slot opportunities, bindings and replay.')
    else:
        print(value)
