"""Freeze the inference sources before materializing RACE. Never pass a reference to a reader."""
from pathlib import Path
from hashlib import sha256
import sys,json
def digest(p):return sha256(p.read_bytes()).hexdigest()
def lock(root):
    return {str(p.relative_to(root).as_posix()):digest(p) for p in sorted(root.rglob('*')) if
        p.is_file() and p.suffix in {'.py','.onnx','.json','.npz'} and 'research' not in p.parts and not p.name.startswith('test')}
def rows(data,k):
    if k=='race':
        p=data/'middle_test'
        assert digest(p)=='4ea3fb86ab6bbf8746dd0eb0ac1961a1fdbd1214d6d5a901c37b0cad5b5c5971'
        import pyarrow.parquet as pq
        panel=[dict(id=f'R{i+1}',text=r['article'],q=r['question'],options=r['options'],correct='ABCD'.index(r['answer']))
              for i,r in enumerate(pq.read_table(p).to_pylist())]
        assert len(panel)==1436 and all(len(r['options'])==4 for r in panel)
        return panel
    p=data/(k+'.jsonl')
    assert digest(p)==dict(mc='0edcca5a0d8ca4cb04bf4e12cb62b4c57d4754648264f4567d68fc53184906f8',sq='c7e0c801daa14ada40e273c734d687481a43fd82edbcd58729a83ae57f75bbd6')[k]
    return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))[:840 if k=='mc' else 3335]
if __name__=='__main__':
    base,root,d,folder=map(Path,sys.argv[1:5])
    frozen=dict(n2=lock(base),n3=lock(root),mini={p:digest(d/p) for p in ('mc_scale.safetensors','mc_dense17.safetensors','sq_dense17.safetensors','verified.safetensors','vocab.txt','config.json')})
    f=folder/'lock.json'
    if not f.exists():f.write_text(json.dumps(frozen,indent=2))
    assert json.loads(f.read_text())==frozen
    print('locked',digest(f),flush=True)
    test=rows(d,'race')
    other={x['text'] for k in ('sq','mc') for x in rows(d,k)}
    other.update(x['text'] for x in map(json.loads,(d/'teach.jsonl').read_text().splitlines()))
    if len(sys.argv)>5:
        other.update(p['context'] for a in json.loads(Path(sys.argv[5]).read_bytes())['data'] for p in a['paragraphs'])
    texts={r['text'] for r in test}
    print('unseen rows',len(test),'distinct passages',len(texts),'overlap',len(texts&other))
    assert not texts&other
