"""This script reads only development stories and keys."""
from collections import Counter
from pathlib import Path
import sys,json,hashlib
from signals import encode,units
from nucleus.competition import Competition

def data(root,split):
    for raw in (root/f'mc160.{split}.tsv').read_text().splitlines():
        name,_,story,*rest=raw.split('\t')
        story=story.replace('\\newline',' ').replace('\\tab',' ')
        for i in range(0,20,5):
            yield name,story,rest[i].partition(':')[2].strip(),rest[i+1:i+5]

def keys(root,split):
    return ['ABCD'.index(x) for x in (root/f'mc160.{split}.ans').read_text().split()]

def fit(root):
    train=list(data(root,'dev'))[:56]
    labels=keys(root,'dev')[:56]
    docs=list(dict.fromkeys(s for _,s,_,_ in train))
    bg=len(docs),dict(Counter(x for s in docs for x in set(encode(s))))
    k=Competition()
    old=[]
    native=[]
    for i,((name,s,q,opts),y) in enumerate(zip(train,labels,strict=True)):
        u=dict(enumerate(units(s),1))
        q=encode(q)
        options=tuple(map(encode,opts))
        old.append((k.associate(u,q,options,bg),y))
        native.append((k.features(u,q,options,bg),y))
        # Force discrimination between correct answers to different questions
        # about the same story. Duplicate strings do not define a unique class.
        start=i-i%4
        peers=tuple(encode(train[j][3][labels[j]]) for j in range(start,start+4))
        if len(set(peers))==4:native.append((k.features(u,q,peers,bg),i%4))
    return dict(documents=bg[0],frequency=dict(bg[1]),original=k.learn_order(old),
                weights=k.learn_order(native),contrasts=len(native)-len(old),
                train_digest=hashlib.sha256(repr([train,labels]).encode()).hexdigest())
if __name__=='__main__':
    result=fit(Path(sys.argv[1]))
    Path('nucleus/order.json').write_text(json.dumps(result,sort_keys=True))
    print({k:v for k,v in result.items() if k!='frequency'})
