"""Exhaust all earlier single lessons, without searching by question or answer.

Use the manifest order across panels. Keep within-panel and cross-panel
pairs separate. Only a target whose surface contains both exact cues can
activate this projection. Index the unchanged source windows once.
"""
from collections import Counter
from hashlib import sha256
import json
import sys
from cemm_lightsaber import induction, roles
from cemm_lightsaber.facade import Reader
from .composition_eval import BASE, PANEL, HERE, cases, digest
from .role_trace import extent


def audit():
    cfg = json.loads((PANEL/'protocol.json').read_text())
    def blank():
        return Reader(seed=(),budget=cfg['budget'],observation_noise=cfg['noise'])

    sources = []
    empty = blank().snapshot()
    for name in cfg['independent']:
        assert digest(BASE/name)==cfg['sha256'][name]
        docs = dict((sid,src) for sid,src,_,_ in cases(BASE/name))
        for sid,src in docs.items():
            words = [roles._words(e) for e in empty.analyze(src).attestations]
            sources.append((name,sid,src,words))
    assert len(sources)==len(set(t[2] for t in sources))==116
    totals = dict(within=Counter(),cross=Counter())
    rows = []
    classes = dict(verbatim=Counter(),other=Counter())
    for i,(name,sid,lesson,_) in enumerate(sources[:-1]):
        r = blank()
        root = induction.source_id(lesson)
        r.ingest(lesson,root=root,family=root)
        before = r.journal()
        snap = r.snapshot()
        templates = snap.views['report_templates']
        for other,tid,article,windows in sources[i+1:]:
            key = 'within' if name==other else 'cross'
            score = totals[key]
            score.update(pairs=1,with_templates=bool(templates))
            if not any(next(roles._captures(words,shape),None)
                       for words in windows for shape in templates
                       if shape[0][0] in words and shape[1][0] in words):
                continue
            exp = snap.analyze(article)
            assert [roles._words(e) for e in exp.attestations]==windows
            proposals = [b for b in roles._reports(snap,exp,True)
                         if any(e.owner==root for e in b.dependencies)]
            score.update(compatible=1,active=bool(proposals),projections=len(proposals))
            for b in proposals:
                # Recompute with every later statement physically absent.
                partial = snap.analyze(article[:b.address.end])
                assert any((p.address.start,p.cue,p.pair,p.assignment)==
                           (b.address.start,b.cue,b.pair,b.assignment)
                           for p in roles._reports(snap,partial,True))
                later = [u for u in exp.relations if u.address.start>=b.address.end
                         and u.cue==b.cue and set(b.pair).intersection(u.pair)]
                score.update(weighted=bool(b.assignment),comparable=bool(later),
                             exact=any(u.pair==b.pair for u in later))
                # A later clause may repeat a literal part of the current
                # source. It cannot by itself separate transfer from copying.
                claim = (*b.pair[0].split(),*b.cue,*b.pair[1].split())
                tokens = roles._words(b.witness)
                copied = any(tokens[t:t+len(claim)]==claim
                             for t in range(len(tokens)-len(claim)+1))
                classes['verbatim' if copied else 'other'].update(
                    proposals=1,weighted=bool(b.assignment),comparable=bool(later),
                    exact=any(u.pair==b.pair for u in later))
                rows.append([key,sid,tid,b.address.start,b.address.end,b.cue,
                             [extent(p)[1:] for p in b.ports],b.assignment,b.open_roles,
                             [extent(e.address)[1:] for e in b.dependencies if e.owner==root],
                             [extent(u.address)[1:] for u in later],copied])
        assert r.journal()==before
    assert sum(t['pairs'] for t in totals.values())==len(sources)*(len(sources)-1)//2
    return dict(totals=totals,by_source_overlap=classes,targets=len({r[2] for r in rows}),
                target_sites=len({(r[2],r[3],r[4]) for r in rows}),
                rows_sha256=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                columns=['group','lesson','target','start','end','cue','ports','assignment',
                         'open','lesson_spans','later_spans','verbatim'],rows=rows)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    text = json.dumps(audit(),indent=1,sort_keys=True,allow_nan=False)
    if '--verify' in sys.argv:
        assert json.loads(text)==json.loads((HERE/'context/history.json').read_text())
        print('Verified every earlier one-story source and every projected prefix.')
    else:
        print(text)
