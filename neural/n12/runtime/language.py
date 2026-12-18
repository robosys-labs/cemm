"""Controlled English adapter. Evidence extraction is separate from transition contracts."""
from collections import defaultdict
from primitives import RoleMemory
from hashlib import sha256
from engine import Machine,BUILTINS,symbol
from recognition import scan,assignments,Witness

FORMS={'observe':['has','owns','owned','had','own','have'],'give':['give','gave','given','gives','handed'],
       'lend':['lend','lent','lends'],'move':['went','moved','goes','go','move','moves','travel','traveled','travelled'],
       'drive':['drove','drives'],'want':['wants','wanted'],'consume':['ate','consumed']}
DET={'a','an','the'}
AUX={'was','were','is','are','did','does','do','not','never','to','by','over','yesterday'}
MODES={'may':'possible','might':'possible','can':'possible','would':'possible','will':'future',
       'almost':'uncertain','supposedly':'uncertain','possibly':'possible','please':'request',
       'should':'request','or':'alternative','if':'conditional','could':'possible'}
def tokenize(s):
    return s.casefold().strip().rstrip('.?!').replace('’',"'").split()

def ids(words):return tuple(symbol(w) for w in words)
def context(w):return int.from_bytes(sha256(' '.join(w).encode()).digest(),'big')
def vocab(v,scope):
    nouns=defaultdict(list)
    ops=defaultdict(list)
    for k,r in v.entities.items():
        if r['scope']==scope:
            for name in [r['label'],*r['aliases']]:
                nouns[ids(tokenize(name))].append(k)
    for k,names in FORMS.items():
        for name in names:ops[ids(tokenize(name))].append(k)
    for name,tag in v.contracts:
        if scope==name:ops[ids(tokenize(tag))].append(tag)
    return nouns,ops

def memory(v,scope):
    for d in v.decisions.values():
        m=d.event['meta']
        if m.get('scope')!=scope:continue
        for i,j,slot in m.get('witness',[]):
            w=m['words']
            yield Witness(1,symbol(scope),d.id,(i,j),ids(w[i:j]),slot,context(w))

def review(v,n):
    """Re-estimate a retained role from other contexts at this knowledge cut."""
    d=v.decisions[n]
    name=d.event['op']
    m=d.event['meta']
    scope=m.get('scope','local')
    row=m.get('words',[])
    bank=RoleMemory(list(memory(v,scope)))
    estimate=bank.estimate(ids(tokenize(name)),1,context(row))
    known=name in BUILTINS or name=='observe' or bool(v.contracts.get((scope,name)))
    return dict(state=estimate.level(known).name,likelihood=str(estimate.likelihood),
                support=estimate.support,opposition=estimate.opposition,held=d.reasons,
                clause=row)

def read(m,raw,at,*,source='speaker',verified=False,origin=None,scope='local',guard=None):
    """One utterance, possibly several locally guarded clauses. Claims by default."""
    w=tokenize(raw)
    if not 1<=len(w)<=96:raise ValueError('1..96 tokens')
    if '?' in raw or w[0] in ('did','does','who','what','where','why','how'):
        return [m.propose('query',{},at=at,mode='question',raw=raw,source=source)]
    if len(w)>2 and w[1] in ('says','said','claims','reported'):
        source=raw.split()[0]
        w=w[2:]
        verified=False
    if len(w)>3 and w[-2:]==['hours','ago'] and w[-3].isdigit():
        at-=int(w[-3])
        w=w[:-3]
    if w[-1:] == ['now']:w=w[:-1]
    # Decode a simple conditional into the same signed guard AST as the structured API.
    # Trial premises run in a disposable journal and can never assert themselves.
    if w.count('if')==1 and 'or' not in w and 'and' not in w:
        k=w.index('if')
        if k:conclusion,premise=w[:k],w[k+1:]
        else:
            cut=next((i for i,x in enumerate(w) if x.endswith(',') or x=='then'),0)
            premise=[x.rstrip(',') for x in w[1:cut+int(w[cut]!='then')]]
            conclusion=w[cut+1:] if cut else []
        if premise and conclusion and not any(t in premise for t in ('a','an','yesterday','ago','says','said','reported','claims')):
            trial=Machine.load(m.dump())
            ns=read(trial,' '.join(premise),at,scope=scope)
            cond=trial.record(ns[0])
            ports=cond['roles']
            if len(ns)==1 and cond['op']=='observe' and cond['mode']=='assert' and all(ports.values()):
                term=[ports['subject'],ports['axis'],ports['value'],cond['positive']]
                guard=term if guard is None else {'all':[guard,term]}
                w=conclusion
    outer=next((MODES[x] for x in w if x in ('if','or')),None)
    v=m.view(at)
    nouns,ops=vocab(v,scope)
    cuts=[0]
    for i,x in enumerate(w):
        if x not in ('and','but'):continue
        # A boundary needs a new predicate and a potential participant.
        right=w[i+1:]
        nextop=next((j for j,y in enumerate(right) if ids([y]) in ops or y in ('is','was')),None)
        if nextop is not None and nextop>0 and any(ids([y]) in nouns for y in right[:nextop]):
            cuts.append(i+1)
    cuts.append(len(w)+1)
    # Multiple objects can share one predicate and source. Each noun gets
    # its own introduction site. Do not consume a rival full clause here.
    if (len(cuts)==2 and len(w)>4 and w[1] in FORMS['observe'] and not outer
        and not set(w)&(MODES.keys()|{'not','never'}) and 'and' in w):
        groups=[]
        buf=[]
        for x in w[2:]:
            if x!='and':buf.append(x.rstrip(','))
            if x=='and' or x.endswith(','):
                if buf:groups.append(buf)
                buf=[]
        if buf:groups.append(buf)
        if len(groups)>1 and all((len(z)==2 and z[0] in ('a','an') and z[1].isalpha())
                                 or v.resolve(' '.join(t for t in z if t not in DET),scope) for z in groups):
            return [_clause(m,w[:2]+z,at,raw,scope,source,verified,origin,guard,outer,0) for z in groups]
    return [_clause(m,w[a:b-1],at,raw,scope,source,verified,origin,guard,outer,a)
            for a,b in zip(cuts,cuts[1:])]

def _clause(m,w,at,raw,scope,source,verified,origin,guard,outer,start):
    if 'yesterday' in w:at-=24
    v=m.view(at)
    nouns,ops=vocab(v,scope)
    terms=ids(w)
    spans=list(scan(terms,nouns,ops,list(memory(v,scope)),context(w)))
    meta=dict(scope=scope,words=w,offset=start,spans=[[h.start,h.end,h.role,h.ref,str(h.score)] for h in spans],
              witness=[],alternatives=[])
    mode=outer or next((MODES[x] for x in w if x in MODES),'assert')
    kw=dict(at=at,raw=raw,source=source,verified=verified,origin=origin,guard=guard,meta=meta,
            mode=mode,positive=not any(x in ('not','never') for x in w))
    def hold(reason,roles=None):
        meta['gap']=reason
        return m.propose('partial',roles or {},**{**kw,'mode':'unresolved'})
    if not w:return hold('empty clause')
    if any(p in raw for p in ('"','“','”')):kw['mode']='quoted'
    # Identity is decided by introduction, never by interning a common noun.
    if len(w)==4 and w[1] in FORMS['observe'] and w[2] in ('a','an') and w[3].isalpha() and kw['positive'] and kw['mode']=='assert' and guard is None:
        who=v.resolve(w[0],scope)
        if len(who)==1:
            ref='intro-'+str(m.clock+1)
            m.entity(ref,w[3].title(),'object',scope)
            return m.fact(ref,'owner',who[0],**kw)
    # Copular and measured propositions. Bind the subject in the same scope.
    for i,x in enumerate(w):
        if x not in ('is','was'):continue
        label=' '.join(t for t in w[:i] if t not in DET)
        prop=None
        if label.endswith("'s height") or label.endswith("'s complexion"):
            label,prop=label.split("'s ")
        who=v.resolve(label,scope)
        rest=[t for t in w[i+1:] if t not in ('not','never','yesterday')]
        if len(who)==1 and rest:
            if prop and ((prop=='height' and len(rest)==2 and rest[0].isdigit() and rest[1]=='cm') or
                         (prop=='complexion' and len(rest)==1)):
                return m.fact(who[0],prop,' '.join(rest),**kw)
            if len(rest)==2 and rest[0]=='in' and rest[1].isalpha():
                return m.fact(who[0],'location',rest[1].title(),**kw)
            if not any(h.role==1 for h in spans):
                meta['gap']='property sense'
                return m.propose('attribute/'+' '.join(rest),dict(subject=who[0]),**kw)
    # Look for the operator independently of actor, item and indirect object.
    preds=[h for h in spans if h.role==1]
    if len(preds)>1:return hold('overlapping operations')
    candidates=[]
    taken=set()
    for i in range(len(w)):
        if i in taken:continue
        bucket=[h for h in spans if not h.role and h.start==i]
        if not bucket:continue
        end=max(h.end for h in bucket)
        candidates.append([h for h in bucket if h.end==end])
        taken.update(range(i,end))
    if len(candidates)>3 or any(len(x)>5 for x in candidates):return hold('binding budget')
    if any(h.start in taken for h in preds):return hold('overlapping roles')
    if preds:
        h=preds[0]
        op=h.ref
        left,right=h.start,h.end
    else:
        gap=[i for i,x in enumerate(w) if i not in taken and x not in DET|AUX|MODES.keys()]
        if not gap or gap!=list(range(min(gap),max(gap)+1)):return hold('operation span')
        left,right=min(gap),max(gap)+1
        op=' '.join(w[left:right])
    if len(candidates)==0:return hold('participants')

    forbidden=[x for i,x in enumerate(w) if i not in taken and not left<=i<right and x not in DET|AUX|MODES.keys()]
    if forbidden:return hold('unattached tokens')
    if mode=='possible' and right<len(w) and w[right] in DET:meta['witness'].append([left,right,1])
    for bucket in candidates:meta['witness'].append([bucket[0].start,bucket[0].end,0])
    spec=v._schema({'op':op,'meta':meta}) or {}
    motion=any(axis=='location' and dest=='$to' for _,axis,dest in spec.get('writes',[]))
    if motion:
        targets=[b for b in candidates if v.entities[b[0].ref]['category']=='place']
        if len(targets)>1:return hold('destination')
    types={k:r['category'] for k,r in v.entities.items()}
    domains={'actor':{'person'},'item':{'object','vehicle','building'},'to':{'person'}}
    if motion:domains['to']={'place'}
    slots=spec.get('required')
    if op=='observe':slots=['actor','item']
    if not slots:slots=['actor','item','to'] if len(candidates)>2 else ['actor','item']
    passive='by' in w and ('was' in w or 'is' in w)
    cues={}
    for bucket in candidates:
        h=bucket[0]
        pos=h.start-1
        while pos>=0 and w[pos] in DET:pos-=1
        if pos>=0 and w[pos] in ('by','to'):cues[h.start]={'actor' if w[pos]=='by' else 'to'}
        elif h.start<left:cues[h.start]={'item' if passive else 'actor'}
        elif not passive:cues[h.start]={'to','item'}
    if len(candidates)<len(slots) and any(x in w for x in ('and','but')):return hold('coordination')
    ranked=[]
    for roles,score in assignments(candidates,slots,domains,types,cues):
        if op=='observe':roles=dict(subject=roles['item'],axis='owner',value=roles['actor'])
        if motion and roles.get('to'):roles['to']=v.entities[roles['to']]['label']
        if roles not in [r for _,r in ranked]:
            ranked.append((score,roles))
            meta['alternatives'].append(dict(roles=roles,role_score=str(score)))
    if not ranked:return hold('no typed binding')
    ranked.sort(key=lambda x:x[0],reverse=True)
    if len(ranked)==1:return m.propose(op,ranked[0][1],**kw)
    common={k:v if all(r[k]==v for score,r in ranked) else None for k,v in ranked[0][1].items()}
    return m.propose(op,common,options=[r for score,r in ranked],**kw)
