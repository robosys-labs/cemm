from pathlib import Path
import sys,zipfile,json,hashlib,collections
lab,u=map(Path,sys.argv[1:])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(name,rows):
    p=Path(name+'.jsonl')
    p.write_text(''.join(json.dumps(x)+'\n' for x in rows),encoding='utf8',newline='\n')
    print(name,len(rows),len(set(x['text'] for x in rows)),sha(p))
assert sha('MCTest.zip')=='31007cfc3a760bc9d3f9aca8579cf5a9408ffc04c34a9c241a26cfb8190ac2d9'
assert sha('MCTestAnswers.zip')=='820639f8fefba60e0c4a739380e372a82c3a1f52ea7374e3fe3d755408546b45'
z=zipfile.ZipFile('MCTest.zip')
za=zipfile.ZipFile('MCTestAnswers.zip')
def mc(size,split):
    prefix=f'mc{size}.{split}'
    raw=z.read('MCTest/'+prefix+'.tsv').decode('utf-8-sig').splitlines()
    keys=(za.read('MCTestAnswers/'+prefix+'.ans') if split=='test' else z.read('MCTest/'+prefix+'.ans')).decode('utf-8-sig').split()
    assert len(keys)==len(raw)*4
    out=[]
    for line in raw:
        name,_,t,*p=line.split('\t')
        t=t.replace('\\newline',' ').replace('\\tab',' ')
        assert len(p)==20
        for i in range(4):
            kind,_,q=p[5*i].partition(':')
            o=p[5*i+1:5*i+5]
            j='ABCD'.index(keys[len(out)])
            out.append(dict(id=name+'.'+str(i+1),split=prefix,kind=kind,text=t,q=q.strip(),options=o,correct=j))
    return out
def source(f):
    p=lab/'u7run'/(f+'.jsonl')
    assert sha(p)==json.loads((u/'evaluation/frozen9.json').read_text())[p.name]
    return list(map(json.loads,p.read_text(encoding='utf8').splitlines()))
old=source('prior7')
sq=[r for r in old if r['split']=='squad_test']
train=mc(160,'train')+mc(500,'train')
test=mc(160,'test')+mc(500,'test')+mc(500,'dev')
assert len(sq)==3335 and len(test)==1040 and len(train)==1480
for x,y in zip([x for x in old if x['split']=='mc_test']+source('mc500'),test[:240]+test[840:],strict=True):
    assert x['q']==y['q'] and x['text']==y['text'] and x['refs'][0]==y['options'][y['correct']]
assert not {x['text'] for x in train}&{x['text'] for x in test}
mix=source('mix7')
assert not {x['text'] for x in sq}&{p for x in mix for p in x['text'].split('\n\n')}
save('sq',sq)
save('fit',mix)
save('mc',test)
save('teach',train)
print(collections.Counter((x['split'],x['kind']) for x in test))
print('duplicate labels',sum(len(set(x['options']))!=4 for x in test))
print('squad repeats',len(sq)-len(set((r['text'],r['q']) for r in sq)))
