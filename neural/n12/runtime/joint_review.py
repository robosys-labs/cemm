"""Recovery of missing grammatical ports, and source-aware neural / native arbitration."""
import numpy as np
from alignment import key,qwords,NEG,MODAL,DET,BE,denied
from neuro_infer import content,surface
from scoring import norm
from evidence_map import load,project
from inspection import typed_gap
IRREG={'flew':'fly','flown':'fly','wrote':'write','written':'write','taught':'teach','bought':'buy',
       'saw':'see','found':'find','sang':'sing','spoken':'speak','spoke':'speak','won':'win','made':'make','drew':'draw',
       'took':'take','brought':'bring','gave':'give','rode':'ride','ate':'eat','broke':'break'}
def lemma(x):return key(IRREG.get(x,x))
def interpret(task,w,events,base_gap):
    if not task and len(w)>=4 and w[0]=='which' and w[2] in IRREG:
        task=('actor',(key(w[1]),),('event',lemma(w[2])),' '.join(w[3:]))
    if not task or task[0] not in ('actor','item'):return dict(condition='open')
    role,goal,rel,obj=task
    if not typed_gap(task,events):
        if (role=='actor' and w[0]=='which' and len(goal)==1 and len(events)<=3 and
                not any(goal[0] in set(map(key,qwords(e['raw']))) for e in events)
                and any('by' in qwords(e['raw']) and lemma(w[2]) in set(map(lemma,qwords(e['raw']))) for e in events)):
            return dict(condition='missing',role='type')
        return dict(condition='open')
    # An ordinal or a time modifier misread as a type does not open an actor obligation.
    if set(goal)&{'first','last','most','second','third','other','earli','recent','often','main','original','many','long'}:
        return dict(condition='incomplete')
    predicate=lemma(w[len(goal)+1] if role=='actor' else w[-1])
    keys=set(content(obj))
    hits=[];anchors=[]
    for e in events:
        ts=qwords(e['raw']);terms={lemma(t) for t in ts}
        if keys and keys&terms:anchors.append(e['id'])
        if predicate not in terms or not keys or not keys<=terms:continue
        state='negative' if denied(ts) else 'uncertain' if set(ts)&MODAL else 'present'
        hits.append((e['id'],state))
    states={z[1] for z in hits}
    if len(states)>1:state='competing'
    elif states:state=next(iter(states))
    elif not keys or anchors or not base_gap and predicate not in set(map(lemma,IRREG)):state='incomplete'
    else:state='missing'
    return dict(condition=state,role=role,predicate=predicate,records=[h[0] for h in hits],anchors=anchors)
def vectors(p,d,answer,base=0):
    # Include the strongest alternatives from both networks. The final slot is the native answer.
    q=set(content(p.q));n=norm(answer);s=p.spans[0][2];raw=p.primary;other=p.secondary
    allowed=set(map(tuple,d.get('spans',())))
    v=d.get('validation',{}).get('mode')
    z=[];valid=[]
    starts=[int(x[:,0].argmax()) for x in (raw,other)]
    ends=[int(x[:,1].argmax()) for x in (raw,other)]
    first=surface(p,*p.spans[0][:2])
    for k,(i,j,score) in enumerate(p.spans[:5]):
        a=surface(p,i,j);m=norm(a)
        begin,end=p.ms[i].start(),p.ms[j].end()
        pair=(base+begin,base+end)
        z.append([min(10,s-score),float(p.start[i]),float(p.end[j]),p.support[i],p.support[j],p.roles[i]==1,p.roles[i]==3,
            p.roles[i]==2,p.roles[j]==2,p.x[i][7]!=1,p.x[i][8]!=p.x[j][8],min(20,j-i),a[0].isupper(),a[0].isdigit(),
            bool(n and m==n),bool(n and m in n),bool(n and n in m),pair in allowed,v=='withheld',v=='filtered',
            starts.count(i),ends.count(j),k==0,len(set(content(a))&q),a[-1] in ',.;:?!',a[0] in ',.;:?!',
            len(m.split()),float(len(p.ms))/200,bool(answer),0.])
        valid.append(bool(m))
    while len(z)<5:z.append(z[-1]);valid.append(False)
    row=next((r[:] for r in z if r[14]),[0.]*len(z[0]))
    row[-1]=1.;row[-2]=bool(answer);row[-3]=len(p.ms)/200;row[-4]=len(n.split())
    row[13]=any(t.isdigit() for t in answer);row[12]=answer[:1].isupper()
    row[14:20]=[bool(n and n==norm(first)),bool(n and norm(first) in n),bool(n and n in norm(first)),bool(allowed),v=='withheld',v=='filtered']
    row[23]=len(q&set(content(answer)))
    z.append(row);valid.append(bool(n))
    return np.asarray(z,'f'),np.asarray(valid)
def assess(p,d,answer,base):
    x,valid=vectors(p,d,answer,base)
    logits=project(x,load('review4.npz'))
    prob=np.where(valid,1/(1+np.exp(-np.clip(logits,-20,20))),0)
    return prob
