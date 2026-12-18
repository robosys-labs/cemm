"""Verify the two U9 baselines, pre-score U10 lock, paired receipts and debugger."""
from pathlib import Path
import hashlib,json,sys
from check9 import verify
from compare10 import interval
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
from debug_nucleus import render

e=base/'evidence10'
def read(n):return json.loads((e/n).read_text(encoding='utf-8-sig'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check():
    verify()
    assert digest(e/'lock.json')=='2db1a52be53560b7c1257253150eacad4bcf691878209b4f32bbfebe9519074a'
    for name,h in read('lock.json').items():
        before=e/(name+'.txt')
        assert digest(before if before.exists() else base/name)==h,name
    scores=read('results.json')
    rows=list(map(json.loads,(e/'paired.jsonl').read_text().splitlines()))
    assert len(rows)==9423 and all(r['writes']==0 for r in rows)
    assert len({r['sha'] for r in rows[702:5953]})==1846
    assert len({r['sha'] for r in rows[:702]})==702
    assert not {r['sha'] for r in rows[:702]}&{r['sha'] for r in rows[702:]}
    for k,z in [('fresh',rows[:702]),('old',rows[702:]),('original',rows[702:5953]),
                ('previous_1090',rows[-1090:]),('mc500',[r for r in rows if r['split']=='mc500'])]:
        group=scores[k]
        for b in ['u9','u10']:
            m=group[b]
            assert m['n']==len(z)
            assert m['exact']==sum(r[b][0] for r in z)
            assert m['wrong_guess']==sum(r[b][2]=='guess' and not r[b][0] for r in z)
            assert m['f1']==round(100*sum(r[b][1] for r in z)/len(z),4)
            assert m['reference_span']==sum(bool(r[b][3]) for r in z)
            assert m['incomplete']==sum(bool(r[b][-1]) for r in z)
        assert group['wins']==sum(r['u10'][0] and not r['u9'][0] for r in z)
        assert group['losses']==sum(r['u9'][0] and not r['u10'][0] for r in z)
        assert group['u10']['entities']==sum(r['entities'] for r in z)
    assert interval(*[[dict(zip(scores['fields'],r[b])) for r in rows[:702]] for b in ['u9','u10']])==scores['intervals']
    assert scores['intervals'][0][0]<0
    assert scores['mc500']['u10']['exact']<read('ember.json')['results']['mc500']['exact']
    traces=read('traces.json')
    assert len(traces)==16
    assert render(traces)==(base/'TRACES.html').read_text(encoding='utf8')
    for r in traces:
        assert r['before']['source']==r['source']==hashlib.sha256(r['text'].encode()).hexdigest()
        assert not r['omitted'] and all(c['restored'] for c in r['cuts'])
        assert r['writes']==0
        for m in r['participants']:
            assert m['ref']['space']==r['space']
            idx=int(m['expr']['ref'].split('/')[1])
            assert r['atoms']['EXPR'][idx]['args'][-1]==m['ref']
    print('U10 lock, 9,423 paired evaluations, paired intervals, 16 diagnostic cases and 82 replays verified.')
    print('Replacement gates failed. Keep current CEMM.')
if __name__=='__main__':check()
