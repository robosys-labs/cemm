"""One-step online slot learner. A lesson is a reversible gradient, never a journal event."""
from dataclasses import dataclass
from weakref import WeakKeyDictionary
import numpy as np
import json,hashlib,tempfile,os
from pathlib import Path
from alignment import qwords,key,NEG,MODAL,AUX,PREP,PRON,DET
from neuro_infer import predict,soft,surface
from nucleus.validation import validate_support
from reading import live
from questions import ask

def evidence(v,sites):
    claims=tuple(v.decisions[i].observation if i in v.decisions else None for i in sites)
    return claims if validate_support(v,tuple(sites),claims) else ()

def intent(q):
    w=qwords(q)
    if len(w)<3 or set(w)&(NEG|MODAL) or w[0] not in ('who','what','where'):return None
    rel=next((key(t) for t in w[1:] if t not in AUX|PREP|DET),None)
    if rel:return w[0],rel

def features(p,rel,validated_name=False):
    # Structured order plus the neural role, support and answer logits.
    hits=[i for i,m in enumerate(p.ms) if key(m[0].casefold())==rel]
    from neuro_infer import content
    query=set(content(p.q))-{rel}
    terms=[key(w[0].casefold()) for w in p.ms]
    rows=[]
    for i,m in enumerate(p.ms):
        h=min((h for h in hits if p.x[h][8]==p.x[i][8]),key=lambda h:abs(h-i),default=None)
        if h is None or i==h or (p.x[i][7]!=1 and not validated_name) or not m[0][0].isalnum():continue
        d=i-h
        connected=any(t in query and p.x[k][8]==p.x[h][8] and (k-h)*d<0 for k,t in enumerate(terms))
        f=[d==-1,d==1,d<0,d>0,m[0].istitle(),p.roles[i]==1,p.roles[i]==3,
           p.support[i]*.25,p.start[i]*.25,p.end[i]*.25,connected]
        rows.append((i,np.array(f,float)))
    return rows

@dataclass
class Lesson:
    owner:tuple
    sites:tuple
    signature:tuple
    gradient:np.ndarray
    width:int
    left:bool
    question:str
    answer:str
    at:int

class Feedback:
    def __init__(self):
        self.lessons=WeakKeyDictionary()
    def teach(self,m,q,answer,*,sites,at=0,scope='local',source=None):
        v=m.view(at,source=source)
        sites=tuple(sorted(sites))
        sig=intent(q)
        if not sig or not evidence(v,sites):raise ValueError('A live source and a single relation are required')
        ev=[v.decisions[i].event for i in sites]
        if ev[0]['meta']['scope']!=scope or sum(map(lambda e:len(e['raw']),ev))>4000:
            raise ValueError('Out of scope')
        text=' '.join(e['raw'] for e in ev)
        if set(qwords(text))&NEG or "n't" in text.casefold():raise ValueError('Unresolved polarity')
        p=predict(text,q,True)
        from neuro_features import TOKEN
        width=len(TOKEN.findall(answer))
        if not 1<=width<=6:raise ValueError('One through six tokens required')
        locations=[(k,k+width-1) for k in range(len(p.ms)-width+1)
                   if surface(p,k,k+width-1).casefold()==answer.casefold()
                   and p.x[k][8]==p.x[k+width-1][8]]
        if len(locations)!=1:raise ValueError('Require a unique source span')
        i,j=locations[0]
        # A teacher-confirmed proper name can contain a capitalized modal.
        # Protect every modal outside that exact source range.
        named=all(t[0].istitle() and t[0].isalpha() for t in p.ms[i:j+1])
        modals=[k for k,t in enumerate(p.ms) if t[0].casefold() in MODAL]
        if any(not (named and i<k<j) for k in modals):raise ValueError('Unresolved polarity')
        rows=features(p,sig[1],validated_name=bool(modals))
        left=any(key(m[0].casefold())==sig[1] and p.x[n][8]==p.x[j][8] for n,m in enumerate(p.ms) if n>j)
        targets=[n for n,(k,f) in enumerate(rows) if k==(j if left else i)]
        if len(targets)!=1 or len(rows)<2:raise ValueError('Require an unambiguous contrast in the evidence')
        X=np.stack([f for _,f in rows])
        base=np.array([p.logits[i,:2].sum() for i,f in rows])
        # Negative cross-entropy gradient for a linear residual readout with a softened teacher prior.
        # Contrast the target against an identical role with the other argument masked.
        gold=X[targets[0]]
        masked=gold.copy()
        masked[-1]=0
        delta=gold-soft(base/4)@X + (gold-masked)*.5
        owner=(ev[0]['source'],scope,ev[0]['meta']['doc'])
        self.lessons.setdefault(m,{})[(owner,sites,sig)]=Lesson(owner,sites,sig,delta,width,left,q,answer,at)
        return float(np.linalg.norm(delta))
    @staticmethod
    def fingerprint(m,sites):
        if not sites or any(type(i)!=int or not 1<=i<=m.clock for i in sites):raise ValueError('Unknown teaching records')
        data=json.dumps([m.record(i) for i in sites],sort_keys=True,ensure_ascii=False)
        return hashlib.sha256(data.encode()).hexdigest()
    def save_lessons(self,m,path):
        # Persist instructions to reconstruct corrections, never executable model objects.
        rows=[]
        for l in self.lessons.get(m,{}).values():
            if not evidence(m.view(l.at,source=l.owner[0]),l.sites):continue
            rows.append(dict(records=self.fingerprint(m,l.sites),sites=l.sites,q=l.question,
                         answer=l.answer,source=l.owner[0],scope=l.owner[1],at=l.at))
        path=Path(path)
        with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False) as f:
            json.dump(dict(version=1,lessons=rows),f,ensure_ascii=False)
        os.replace(f.name,path)
        return len(rows)
    def load_lessons(self,m,path):
        data=json.loads(Path(path).read_text(encoding='utf8'))
        if data.get('version')!=1:raise ValueError('Lesson format')
        tmp=Feedback()
        for row in data['lessons']:
            if row.pop('records')!=self.fingerprint(m,row['sites']):raise ValueError('Changed teaching records')
            if not evidence(m.view(row['at'],source=row['source']),row['sites']):continue
            tmp.teach(m,**row)
        self.lessons[m]=tmp.lessons.get(m,{})
        return len(self.lessons[m])
    def locate(self,m,v,docs,q,scope):
        from neuro_infer import content
        sig=intent(q)
        if not sig:return {}
        anchors=set(content(q))-{sig[1]}
        if not anchors:return {}
        allowed={t.owner[:2] for t in self.lessons.get(m,{}).values()
            if t.signature==sig and evidence(v,t.sites)}
        return {doc:ev for doc,ev in docs.items() if (ev[0]['source'],scope) in allowed
            and any(anchors|{sig[1]}<=set(content(e['raw'])) for e in ev)}
    def learn(self,m,q,**kw):
        """Opt-in distillation of a unique independently constrained native reading."""
        r=ask(m,q,kw.get('at',0),scope=kw.get('scope','local'),source=kw.get('source'),audit=True)
        d=r.details or {}
        c=d.get('candidates',[])
        if (r.status!='guess' or d.get('validation',{}).get('mode')!='constrained'
            or len(c)!=1 or not c[0].get('support') or c[0].get('assumption') or d.get('disputes')):
            raise ValueError('No independent constrained reading')
        return self.teach(m,q,r.a,sites=c[0]['support'],**kw)
    def adjust(self,m,v,p,owner):
        sig=intent(p.q)
        active=[t for t in self.lessons.get(m,{}).values()
                if t.owner[:2]==owner[:2] and t.signature==sig and evidence(v,t.sites)]
        if not active:return {},[]
        if len({(t.width,t.left) for t in active})!=1:return {},[]
        grad=np.mean([t.gradient for t in active],axis=0)
        width=active[0].width
        offsets={}
        rows=features(p,sig[1])
        # Avoid reusing the teacher's actor when the queried object belongs to another clause.
        linked=[(k,f) for k,f in rows if f[-1]]
        for k,f in linked or rows:
            i=k-width+1 if active[0].left else k
            j=i+width-1
            if not 0<=i<=j<len(p.ms) or p.x[i][8]!=p.x[j][8]:continue
            if any(not t[0][0].isalnum() or key(t[0].casefold())==sig[1] for t in p.ms[i:j+1]):continue
            offsets[i,j]=float(np.clip(3*(f@grad),-7,7))
        if not offsets:return {},[]
        return offsets,sorted({i for t in active for i in t.sites})
