"""New SQuAD passages. Select only after the runtime lock. No answer keys in prediction arguments."""
from pathlib import Path
import os,sys,json,hashlib
from check_panels import digest,rows
def fingerprint(t):return hashlib.sha256(''.join(c for c in t.casefold() if c.isalnum()).encode()).hexdigest()
def select(d,f,dev,train):
    h=json.loads((f/'lock.json').read_bytes())
    assert digest(Path(__file__))==h['extra8']
    assert digest(dev)=='95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9'
    assert digest(train)=='3527663986b8295af4f7fcdff1ba1ff3f72d07d61a20f487cb238a6ef92fd955'
    excluded={fingerprint(x['text']) for x in rows(d,'sq')}
    seen={fingerprint(x['q']) for x in rows(d,'sq')}
    for r in map(json.loads,(d/'fit.jsonl').read_bytes().splitlines()):
        excluded.update(fingerprint(t) for t in r['text'].split('\n\n'))
        seen.add(fingerprint(r['q']))
    excluded.update(fingerprint(r['context']) for a in json.loads(train.read_bytes())['data'] for r in a['paragraphs'])
    data=[]
    for art in json.loads(dev.read_bytes())['data']:
        for para in art['paragraphs']:
            t=para['context']
            if fingerprint(t) in excluded:continue
            for q in para['qas']:
                if fingerprint(q['question']) in seen:continue
                data.append(dict(text=t,id=q['id'],q=q['question'],refs=[r['text'] for r in q['answers']]))
    assert len(data)==len({x['id'] for x in data})
    p=f/'extra-panel.json'
    if p.exists():assert data==json.loads(p.read_bytes())
    else:p.write_text(json.dumps(data))
    (f/'extra-hash.txt').write_text(digest(p))
    print('extra',len(data),len({x['text'] for x in data}),digest(p))
def panel(f):
    p=f/'extra-panel.json'
    assert digest(p)==(f/'extra-hash.txt').read_text()
    return json.loads(p.read_bytes())
if __name__=='__main__':select(*map(Path,sys.argv[1:]))
