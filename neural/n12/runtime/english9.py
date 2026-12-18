"""English occurrence adapter. Retain incomplete frames and addresses independently of the older chart."""
from dependency5 import lemma,Clause,parse
from english8 import restrictions,qualifications,head,reporting
from alignment import qwords,PRON,DET,AUX,PREP
from neuro_features import TOKEN
from semantic_math.world9 import Step
from semantic_math.completion import assess_scope
from collections import defaultdict
from functools import lru_cache
from grounded5 import date
from prose import split
from types import SimpleNamespace
from bisect import bisect_right
from scoring import norm
from lex11 import canonical,identity,addresses,terms
ROLES=('actor','patient','place','time','destination','origin','partner','property','attribute','quantity','relation','other')
KINDS=('named','nominal','measure','date','property','reference')
ADJUNCTS={'at':'place','near':'place','in':'place','on':'place','to':'destination','from':'origin','with':'partner','during':'time','by':'actor','of':'attribute'}
@lru_cache(4096)
def role(tag,dep):
    if dep in ('nsubj','csubj'):return 'actor'
    if dep in ('dobj','nsubjpass','obj','pobj','iobj','dative'):return 'patient'
    if dep in ('acomp','attr','oprd'):return 'property'
    if dep in ('poss','appos','compound','amod'):return 'attribute'
    if dep=='nummod':return 'quantity'
    return 'other'
def kind(c,i):
    if c.w[i]in PRON:return 'reference'
    if date(c.w[i]):return 'date'
    if c.tag[i]=='CD':return 'measure'
    if c.tag[i].startswith('NNP'):return 'named'
    if c.tag[i].startswith('JJ'):return 'property'
    return 'nominal'
def embedded(c,i):
    for _ in range(6):
        if c.dep[i]!='conj' or c.head[i]==i or c.head[i]>=len(c.w):break
        i=c.head[i]
    return i
def request(q):
    # Deliberately independent of passage predicate availability. Alternatives survive along with the root.
    w=qwords(q);keys=terms(q)
    lexical=set(keys)
    want=set();verbs=[];query_clause=None
    if w:
        if w[0]in ('when',)or set(w[:3])&{'date','year','years','time'}:want.add('time')
        if w[0]=='where':want.update(('place','destination','origin'))
        if w[:2]in (['how','many'],['how','much']):want.add('quantity')
        for c in parse([(1,q)]):
            query_clause=c
            for j,t in enumerate(c.tag):
                if c.w[j] in keys and t.startswith('V'):
                    lexical.discard(c.w[j]);lexical.add(canonical(c.w[j],t))
                if t.startswith('V') and c.w[j] not in AUX:verbs.append(canonical(c.w[j],t))
                if c.w[j]in ('who','which','what','whom','whose'):
                    h=c.head[j]if c.dep[j]=='det' and c.head[j]<len(c.w)else j
                    r=role(c.tag[h],c.dep[h])
                    if r!='other':want.add(r)
    return SimpleNamespace(keys=lexical,want=want,verbs=verbs,qualified=qualifications(w),words=w,clause=query_clause)
def steps(c):
    marks=list(restrictions(c));reported=reporting(c);n=len(c.w);names=addresses(c)
    for i,t in enumerate(c.tag):
        if not (t.startswith(('NN','JJ','PRP'))or t=='CD'):continue
        if not c.w[i][0].isalnum():continue
        j=embedded(c,i);h=c.head[j]
        if h>=n:continue
        target=head(c,j)
        if target is None:target=h
        r=role(t,c.dep[j]);k=kind(c,i)
        if c.dep[j]=='pobj':r=ADJUNCTS.get(c.w[h],'relation')
        if k=='date':r='time'
        elif k=='measure' and r=='other':r='quantity'
        if r=='other'and c.dep[i]=='compound':r='attribute'
        scope=assess_scope({target},marks)
        if reported and scope=='clear':scope='reported'
        # Preserve the lexical property anchor. An adjective is not one universal state dimension.
        op=canonical(c.w[target],c.tag[target])
        if r=='property' and op=='be':op='property.'+identity(c.w[i])
        identifier=names.get(i,identity(c.w[i])) if k!='reference' else ''
        yield i,Step(c.site,target,op,r,identifier,k,scope)
def restored(text,packed):
    clauses={}
    units=dict(enumerate(split(text),1))
    for site,tags,deps,links in packed:
        raw=units[site][1];ms=list(TOKEN.finditer(raw))
        assert len(ms)==len(links)
        kids=[[]for _ in ms]
        for j,k in enumerate(links):
            if k!=j and k<len(kids):kids[k].append(j)
        clauses[site]=Clause(site,raw,ms,[m[0].casefold().replace('’',"'") for m in ms],deps,tags,links,kids)
    return clauses
def render(clauses,starts):
    index={};byid=defaultdict(list);byrecord=defaultdict(set)
    for site,c in clauses.items():
        for i,s in steps(c):
            index[starts[site]+c.ms[i].start()]=(s,c,i)
            if s.identity:byid[s.identity].append(s)
            byrecord[site].add(s.operator)
    return SimpleNamespace(index=index,byid=byid,byrecord=byrecord)
def bound(doc,ms,i,j):
    # Prefer the head whose governor lies outside the proposed constituent.
    best=None;score=-100
    a,b=ms[i].start(),ms[j].end()
    for p in range(i,j+1):
        node=doc.index.get(ms[p].start())
        if not node:continue
        s,c,k=node
        h=c.head[k]
        outer=h==k or h>=len(c.ms) or not a<=ms[p].start()+c.ms[h].start()-c.ms[k].start()<b
        value=4*int(outer)+2*int(s.role not in ('other','attribute'))+int(s.kind!='reference')
        if value>score:score=value;best=node
    return best
