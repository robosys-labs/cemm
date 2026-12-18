"""Explicitly released role corrections. No answer strings, source sites or event instances."""
from dataclasses import dataclass,asdict
import hashlib,json,os,tempfile,re
from pathlib import Path
import numpy as np
from role_feedback import evidence,intent,features
from alignment import denied,qwords,MODAL
from neuro_infer import content

@dataclass(frozen=True)
class Skill:
    domain:str
    scope:str
    signature:tuple
    width:int
    left:bool
    gradient:tuple
    origin:str
    def __post_init__(self):
        if (not all(isinstance(t,str) and 0<len(t)<=150 for t in (self.domain,self.scope,*self.signature))
            or len(self.signature)!=2 or self.signature[0] not in ('who','what','where')
            or type(self.left)!=bool or type(self.width)!=int or not 1<=self.width<=6
            or len(self.gradient)!=11 or not all(type(t) in (float,int) and -3<=t<=3 for t in self.gradient)
            or not re.fullmatch('[0-9a-f]{64}',self.origin)):raise ValueError('Invalid role correction')
    def tag(self):
        return hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()

@dataclass(frozen=True)
class Alias:
    domain:str
    scope:str
    form:str
    operation:str
    origin:str
    def __post_init__(self):
        from event_slots import verbs
        if (self.operation not in ('give','lend') or not self.domain or not self.scope or self.form in verbs
            or not re.fullmatch('[a-z]{2,40}',self.form) or not re.fullmatch('[0-9a-f]{64}',self.origin)):
            raise ValueError('Invalid learned operation')
    def tag(self):return hashlib.sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()

class TransferBank:
    def __init__(self):self.entries={};self.operations={};self.revoked=set()
    def demonstrate(self,sentence,*,prior,effect,domain,scope='local'):
        """A reviewed state change teaches a verb only when exactly one contract reproduces it."""
        from event_slots import propose
        from meaning_bridge import simulate,semantic_step
        w=qwords(sentence)
        if len(w)<4 or len(prior)!=3 or len(effect)!=3:raise ValueError('Incomplete example')
        matches=[]
        for op in ('give','lend'):
            proposal=propose(2,sentence,aliases={w[1]:op})
            if not proposal or proposal.operation!=op:continue
            events={1:('observe',dict(zip(('subject','axis','value'),prior)),''),2:(op,dict(proposal.arguments),sentence)}
            timeline,index=simulate(events)
            last=next(timeline.decisions[n] for n,k in index.items() if k==2)
            if (last.phase=='applied' and last.inputs and last.writes==[list(effect)]
                and semantic_step(last,timeline,2)['supported']):matches.append(op)
        if len(matches)!=1:raise ValueError('A unique guarded effect is required')
        origin=hashlib.sha256(json.dumps([sentence,prior,effect]).encode()).hexdigest()
        skill=Alias(domain,scope,w[1],matches[0],origin)
        if skill.tag() in self.revoked:raise ValueError('Revoked operation')
        self.operations[skill.tag()]=skill
        return skill.tag()
    def aliases(self,domain,scope):
        mapping={}
        for op in self.operations.values():
            if op.domain==domain and op.scope==scope:mapping.setdefault(op.form,set()).add(op.operation)
        return {k:next(iter(v)) for k,v in mapping.items() if len(v)==1}
    def export(self,reader,m,*,domain):
        live=[z for z in reader.lessons.get(m,{}).values()
              if evidence(m.view(z.at,source=z.owner[0]),z.sites)]
        if len(live)!=1:raise ValueError('One active reviewed lesson required')
        z=live[0]
        item=Skill(domain,z.owner[1],tuple(z.signature),z.width,bool(z.left),tuple(map(float,z.gradient)),reader.fingerprint(m,z.sites))
        tag=item.tag()
        if tag in self.revoked:raise ValueError('Revoked lesson')
        self.entries[tag]=item
        return tag
    def revoke(self,tag):
        if tag in self.operations:self.operations.pop(tag)
        else:self.entries.pop(tag)
        self.revoked.add(tag)
    def save(self,path):
        path=Path(path)
        with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf8') as tmp:
            json.dump(dict(version=1,entries={k:asdict(x) for k,x in self.entries.items()},
                operations={k:asdict(x) for k,x in self.operations.items()},revoked=sorted(self.revoked)),tmp,allow_nan=False)
        os.replace(tmp.name,path)
    @classmethod
    def load(cls,path):
        data=json.loads(Path(path).read_text(encoding='utf8'));r=cls()
        if data['version']!=1:raise ValueError('Unknown bank format')
        r.revoked=set(data['revoked'])
        for k,d in data['operations'].items():
            op=Alias(**d)
            if op.tag()!=k or k in r.revoked:raise ValueError('Changed or revoked operation')
            r.operations[k]=op
        for k,d in data['entries'].items():
            d.update(signature=tuple(d['signature']),gradient=tuple(d['gradient']))
            x=Skill(**d)
            if k!=x.tag() or k in r.revoked:raise ValueError('Changed or revoked lesson')
            r.entries[k]=x
        return r
    def propose(self,p,domain,scope):
        sig=intent(p.q)
        if not sig or not domain:return {},[]
        matches={k:x for k,x in self.entries.items() if (x.domain,x.scope,x.signature)==(domain,scope,sig)}
        specs={(x.width,x.left) for x in matches.values()}
        if len(specs)!=1:return {},[]
        anchors=set(content(p.q))-{sig[1]}
        if not anchors or not anchors<=set(content(p.text)):return {},[]
        tokens=qwords(p.text)
        if denied(tokens) or set(tokens)&MODAL:return {},[]
        width,left=specs.pop()
        grad=np.mean([x.gradient for x in matches.values()],axis=0)
        offsets={}
        from alignment import key
        for k,f in features(p,sig[1]):
            if not f[-1]:continue
            i=k-width+1 if left else k;j=i+width-1
            if not 0<=i<=j<len(p.ms) or p.x[i][8]!=p.x[j][8]:continue
            if any(not t[0][0].isalnum() or key(t[0].casefold())==sig[1] for t in p.ms[i:j+1]):continue
            if width>1 and sig[0]=='who' and not all(t[0].istitle() for t in p.ms[i:j+1]):continue
            offsets[i,j]=float(np.clip(3*(f@grad),-7,7))
        return (offsets,sorted(matches)) if offsets else ({},[])
