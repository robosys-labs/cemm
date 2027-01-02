"""Measure actual source-dependent transfer and controlled counterfactuals."""
from collections import Counter
from itertools import groupby, product
import json
import sys
from unittest.mock import patch

from cemm_lightsaber import roles, learning, induction, facade, memory
from .composition_eval import BASE, HERE, PANEL, cases, digest
from .diagnostics import code
from .role_trace import record, extent
from .roles_eval import outcome

DIR = HERE/'context'
D = json.loads((DIR/'controls.json').read_text())


def swaps():
    """Keep every target fixed within an intervention. No generated row
    counts as a new independent family or enters the ordinary prose panel.
    """
    event,report = D['opaque'].rstrip('.').split('. ')
    x,p,z,q,y = event.split()
    a,b,c,d,e = D['target'].rstrip('.').split()
    cue = report.split()[1]
    free = D['query'].split()[0]
    totals = Counter()
    records = []
    for reverse,flip,script,copy in product((False,True),repeat=4):
        def clause(*words):
            return ' '.join(reversed(words) if reverse else words)
        def sentence(first,last):
            return ' '.join((last,cue,first) if flip else (first,cue,last))
        def encode(s):
            return ''.join(chr(ord(t)+0x5400) if t.isalnum() else t for t in s) if script else s
        source = encode(clause(a,b,c,d,e)+'.')
        query = encode(sentence(free,c)+'?')
        r = facade.Reader(seed=())
        prompt = source+'\n'+query
        assert outcome(r,prompt).estimate is None
        pair = []
        for i,(person,expected) in enumerate(((x,a),(y,e))):
            lesson = encode(clause(x,p,z,q,y)+'. '+sentence(person,z)+'.')
            if not i:
                r.ingest(lesson,root='a',family='family')
                if copy:
                    r.ingest(lesson,root='copy',family='family')
            else:
                if copy:
                    r.retract('copy')
                r.correct('a',lesson,new_root='b')
            before = r.journal()
            preview = r.role_preview(source).reports
            wanted = encode(expected)
            values = (encode(c),wanted) if flip else (wanted,encode(c))
            assert any(f.arguments==values and f.cue==(encode(cue).casefold(),) for f in preview)
            p1 = outcome(r,prompt)
            assert p1.estimate==wanted and p1.best is None
            assert before==r.journal() and not r.learning_events()
            with patch.object(roles,'_reports',return_value=()):
                ablated = outcome(r,prompt)
            assert ablated.estimate is None
            operands = source.rstrip('.').split()
            totals.update(cases=1,estimate=p1.estimate==wanted,selected=p1.best is not None,
                          first=operands[0]==wanted,last=operands[-1]==wanted)
            pair.append([wanted,p1.score(wanted),p1.score(None)])
        r.retract('b')
        assert outcome(r,prompt).estimate is None
        assert outcome(facade.Reader.replay(before),prompt).estimate==wanted
        records.append([reverse,flip,script,copy,pair])
    return dict(totals=totals,records=records)


def diagnose():
    rows = []
    for source,query,keys in [('fresh','ask',['example','swapped']),
                              ('target','query',['opaque','opposite']),
                              ('target','alternative',['translation','opposite_order'])]:
        r = facade.Reader(seed=())
        text = D[source]+'\n'+D[query]
        steps = [record(outcome(r,text))]
        r.ingest(D[keys[0]],root='t',family='f')
        saved = r.journal()
        steps.append(record(outcome(r,text)))
        r.correct('t',D[keys[1]],new_root='u')
        steps.append(record(outcome(r,text)))
        r.retract('u')
        steps.extend(record(outcome(k,text)) for k in (r,facade.Reader.replay(saved)))
        assert steps[1]==steps[-1] and steps[0]['estimate']==steps[-2]['estimate']
        rows.append([source,query,keys,steps])
    methods = {
        induction.partitions:'A partition already holds the missing interval, formerly only as a cue.',
        induction.project:'The original direct projection requests one of two outside arguments.',
        roles._insets:'Retain both sides of an interior constraint on one addressed window.',
        roles._context:'Keep displacement and approximate forms explicit.',
        roles.templates:'Align a later observation and keep opposing values on the same interior role.',
        memory.report_templates:'The projection is derived from live observations at the current revision.',
        roles._reports:'Substitute new participants before a question. Never borrow future measurements.',
        learning.assignment_weights:'Shared-origin likelihoods over rival role assignments and independence.',
        roles.extend:'Preserve the existing interpretation of an effect or fully matched field.',
        facade._bind:'Recognize repeated support without inventing a later intervention.'}
    return dict(steps=rows,methods={f.__qualname__:dict(code(f),note=msg) for f,msg in methods.items()})


def corpus():
    config = json.loads((PANEL/'protocol.json').read_text())
    counts = [Counter() for _ in range(3)]
    events = []
    for name in config['independent']:
        assert digest(BASE/name)==config['sha256'][name]
        past = []
        for sid,items in groupby(cases(BASE/name),key=lambda t:t[0]):
            group = list(items)
            src = group[0][1]
            for n,total in enumerate(counts):
                if n>len(past):
                    break
                reader = facade.Reader(seed=(),budget=config['budget'],observation_noise=config['noise'])
                for story in past[len(past)-n:]:
                    root = induction.source_id(story)
                    reader.ingest(story,root=root,family=root)
                frozen = reader.journal()
                snap = reader.snapshot()
                exp = snap.analyze(src)
                candidates = tuple(roles._reports(snap,exp,True))
                total.update(stories=1,questions=len(group),proposals=len(candidates),
                             active=bool(candidates),with_weight=sum(bool(o.assignment) for o in candidates))
                for o in candidates:
                    # Reopen exactly the prefix, excluding every subsequent statement.
                    early = reader.role_preview(src[:o.address.end]).reports
                    assert any((p.arguments,p.cue,p.address.start,p.assignment)==
                               (o.arguments,o.cue,o.address.start,o.assignment) for p in early)
                    measured = [row for row in exp.relations if row.address.start>=o.address.end
                                and row.cue==o.cue and set(row.pair).intersection(o.pair)]
                    total.update(comparable=bool(measured),matches=any(m.pair==o.pair for m in measured))
                    events.append(dict(panel=name,story=sid,prior=n,revision=snap.revision,
                        site=extent(o.address),cue=o.cue,ports=list(map(extent,o.ports)),
                        evidence=[extent(e.address) for e in o.dependencies],assignment=o.assignment,
                        unresolved=o.open_roles,measured=[extent(m.address) for m in measured]))
                assert reader.journal()==frozen
            past.append(src)
    assert [c['questions'] for c in counts]==[504,491,478]
    return dict(counts=counts,proposals=events)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    result = dict(controls=swaps(),trace=diagnose(),source=corpus())
    text = json.dumps(result,sort_keys=True,indent=1,allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(text)==json.loads((DIR/'transfer.json').read_text())
        print('Verified all source-only comparisons and held-out role switches.')
    else:
        print(text)
