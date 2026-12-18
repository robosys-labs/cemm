"""Verify package integrity, the locked reader and the independently scored receipt counts."""
from pathlib import Path
from hashlib import sha256
import json
base=Path(__file__).resolve().parents[1]
e=base/'evidence'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(p):return sha256(p.read_bytes()).hexdigest()
def verify():
    if (base/'SHA256SUMS').exists():
        sums=(base/'SHA256SUMS').read_text().splitlines()
        for line in sums:
            h,name=line.split('  ',1)
            assert digest(base/name)==h,name
        print(len(sums),'package hashes verified')
    for sub in ['locked','']:
        for name,h in read(e/sub/'lock.json').items():
            original=e/sub/(name+'.txt')
            assert digest(original if original.exists() else base/name)==h,name
    receipts=list(map(json.loads,(e/'receipts.jsonl').read_text().splitlines()))
    assert len(receipts)==8721
    summary=read(e/'results.json')
    for label,left,right in [('original',0,5251),('reserved',7631,8721),('links',7721,8721),('pairs',7631,7721)]:
        for build in ('u8','u9'):
            m=summary[label][build]
            assert m['n']==right-left
            assert m['exact']==sum(r[build]['exact'] for r in receipts[left:right])
            assert m['span']==sum(r[build]['candidate_form'] for r in receipts[left:right])
    replay=read(e/'replay.json')
    for r in replay['changes']:
        assert receipts[r['index']]['u9']==r['before']
        receipts[r['index']]['u9']=r['after']
    for label,items in [('total',receipts),('reserved',receipts[7631:]),('prior',receipts[:5251])]:
        assert replay[label]['exact']==sum(r['u9']['exact'] for r in items)
    assert read(e/'withdrawal.json')['n']==summary['reserved']['u9']['exact']
    for k in ('no-activation','no-analogies','no-mentions','no-descriptions'):
        report=read(e/(k+'.json'))['reserved']
        assert report['disabled']['n']==1090
        assert report['u9']['exact']==summary['reserved']['u9']['exact']
    print('Both runtime locks,',len(receipts),'paired rows and',len(replay['changes']),'replay differences verified')
if __name__=='__main__':verify()

