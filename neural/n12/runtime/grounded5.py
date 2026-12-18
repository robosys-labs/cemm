"""Open-predicate passage charts projected onto CEMM's native signed meaning algebra.

The neural parser sees source clauses separately from the request. No option
or candidate answer enters chart construction. Query variables are bound by
the substrate, never by asserting a proposed answer.
"""
from collections import defaultdict
import re
from dataclasses import dataclass
from dependency5 import parse,lemma
from alignment import qwords,DET,PRON,MODAL,NEG,denied,AUX,PREP
from reading import live
from role_feedback import evidence
from engine import Machine
from scoring import norm
from semantic_math.truth import atom,Var,Literal,Rule,Evidence,Validity,project
from semantic_math.values import q as timepoint

def label(x):return ' '.join(t for t in qwords(x) if t not in DET)
def phrase(ws):return ' '.join(t for t in ws if t not in DET)
def literal(kind,**roles):
    return Literal(atom('op:'+kind,**{'role:'+k:v for k,v in roles.items() if v is not None}))
def val(lit,r):return dict(lit.atom.args).get('role:'+r)
X=Var('answer');A=Var('entity');B=Var('intermediate')
COLORS=set('red orange yellow green blue violet black white grey gray pink brown silver purple gold golden turquoise scarlet navy maroon indigo beige teal crimson'.split())
QUAL=set('first last most least old long many much same other several few more earlier previous later other also now always once mainly originally normally often'.split())
TIME=set('yesterday today tomorrow january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday'.split())
def date(t):return bool(re.fullmatch(r'\d{3,4}s?',t)) or t in TIME
def calendar_span(c,k):
    w=c.w;l=r=k
    if w[k] in TIME:
        if k and w[k-1].isdigit() and 0<int(w[k-1])<=31:l-=1
        if k+1<len(w) and w[k+1].isdigit() and int(w[k+1])<=31:r+=1
        j=r+1+int(w[r+1:r+2]==[','])
        if j<len(w) and re.fullmatch(r'\d{3,4}',w[j]):r=j
    return c.raw[c.ms[l].start():c.ms[r].end()]
def usable(t):return t and t not in PRON|{'i','this','that','who','which','what','someone','one'} and len(t.split())<=7
def scope_safe(c):
    return (not set(c.w)&{'if','unless','possibly','allegedly','reportedly','may','might','would','could','should','supposedly','perhaps','either','or','said','claimed','reported','says','believes','think','thought','planned'}
            and not any(k in c.raw for k in ('"','“','”','?')))
@dataclass
class Assertion:
    site:int
    literal:Literal
    positive:bool=True

class Chart:
    def __init__(self,rows):
        self.facts=[];self.surface={};self.history=defaultdict(list);self.events=set()
        self.clauses={c.site:c for c in parse(rows)}
        self.unknown=[]
        for c in self.clauses.values():self.add(c)
    def add(self,c):
        w=c.w
        if not scope_safe(c):
            self.unknown.append(c.site);return
        def term(i,det=False):
            if i is None:return None
            s=c.chunk(i,det);t=label(s)
            if not usable(t):return None
            self.surface[c.site,t]=s
            return t
        def add(kind,**roles):
            if not any(x is None or x=='' for x in roles.values()):
                self.facts.append(Assertion(c.site,literal(kind,**roles),not denied(w)))
        def state(s,axis,v):
            if s and v:
                add('state',subject=s,dimension=axis,value=v)
                self.history[s,axis].append((c.site,v,not denied(w)))
        def amount(k):
            # An unpunctuated calendar-like numeral is ambiguous as a count.
            if re.fullmatch(r'[12]\d{3}',w[k]):return
            if any(t in ('over','under','about','around','than','almost','nearly','approximately','between') for t in w[max(0,k-2):k]):return
            left=k
            while left and c.tag[left-1]=='CD':left-=1
            raw=c.raw[c.ms[left].start():c.ms[k].end()]
            key=label(raw)
            if key:self.surface[c.site,key]=raw;return key
        for k,num in enumerate(w):
            if c.tag[k]!='CD' or c.dep[k]!='nummod':continue
            u=c.head[k]
            if u<=k or u>=len(w) or w[u] in TIME or not c.tag[u].startswith('NN'):continue
            if any(t in ('over','about','around','than','almost','nearly','approximately','between') for t in w[max(0,k-2):k]):continue
            if k and w[k-1] in ('-',',','to','and') or u>k+3:continue
            add('relation',predicate='quantity',subject='clause:'+str(c.site),unit=lemma(w[u]),other=amount(k))
        for j,word in enumerate(w):
            if c.dep[j] not in ('ROOT','conj') or not c.tag[j].startswith('V'):continue
            if c.dep[j]=='conj' and c.child(j,'nsubj','nsubjpass') is None:continue
            if any(c.dep[i] in ('conj','cc') for i in c.children[j] if i<j):continue
            pred=lemma(word)
            subj=c.child(j,'nsubj','nsubjpass')
            if subj is None:continue
            if c.child(subj,'conj','cc') is not None:continue
            s=term(subj)
            if not s:continue
            obj=c.child(j,'dobj','obj')
            if obj is not None and c.child(obj,'conj','cc') is not None:continue
            comp=c.child(j,'acomp','attr','oprd')
            passive=c.dep[subj]=='nsubjpass' or c.child(j,'auxpass') is not None
            if not passive and obj is None and word=='called':obj=comp
            if word in ('named','called','nicknamed') and passive:
                alias=term(comp if comp is not None else obj)
                add('designation',subject=s,name=alias)
            if pred=='be' or word in ('became','becomes','turned','turns','remained','grew'):
                if comp is not None:
                    value=term(comp)
                    if value and c.tag[comp].startswith('NN') and value!=s:
                        part=c.prep(comp,'of')
                        if part is not None:add('relation',predicate=value,subject=s,other=term(part))
                        if c.tag[comp].startswith('NNP'):
                            if c.child(comp,'det','appos','prep') is None:add('designation',subject=s,name=value)
                        elif c.child(comp,'prep','relcl','acl','appos') is None:add('type',subject=s,category=value)
                    if value and (c.tag[comp].startswith('JJ') or value in COLORS):
                        state(s,'color' if value in COLORS else 'quality',value)
                loc=c.prep(j,'in','at','inside','within')
                if loc is not None and not date(w[loc]):
                    dest=term(loc)
                    if dest!=s:add('relation',predicate='in',subject=s,other=dest)
                if pred=='be':continue
            if pred in ('contain','includ') and obj is not None:
                add('relation',predicate='in',subject=term(obj),other=s)
            if pred in ('have','has') and obj is not None:
                add('relation',predicate='has',subject=s,other=term(obj))
            actor,patient=(term(c.prep(j,'by')),s) if passive else (s,term(obj,True))
            event=dict(predicate=pred)
            if actor:event['actor']=actor
            if patient:event['patient']=patient
            if not actor and not patient:continue
            for p in c.children[j]:
                if w[p] in ('in','at','on','to','during','from','near','for','with','by'):
                    k=c.child(p,'pobj')
                    if k is None:continue
                    t=term(k)
                    if not t:continue
                    if date(w[k]):
                        if w[p] in ('in','on','during'):
                            shown=calendar_span(c,k);canonical=label(shown)
                            self.surface[c.site,canonical]=shown
                            event.setdefault('time',canonical)
                            year=re.search(r'\b\d{3,4}\b',shown)
                            if year:event.setdefault('year',year[0])
                    elif w[p] in ('in','at','to','near','from','with'):
                        if c.child(k,'prep','relcl','acl','conj') is not None:continue
                        event.setdefault({'from':'origin','with':'partner'}.get(w[p],'place'),t)
            if obj is not None:
                num=c.child(obj,'nummod')
                if num is not None:
                    event.update(count=amount(num),unit=lemma(w[obj]))
                    if not event['count']:del event['count']
            self.events.add(pred)
            add('event',**event)
    def surface_of(self,sites,value):
        return next((self.surface[k,value] for k in reversed(sites) if (k,value) in self.surface),value)

def numeric(w,chart):
    unit=None
    if w[:2]==['how','many']:
        if len(w)<4 or set(w)&{'total','combined','both','altogether','more','fewer','other','more','additional'}:return
        idx=next((j for j in range(2,min(len(w),6)) if w[j] in AUX),3)
        if idx<3:return
        unit=lemma(w[idx-1]);field='other'
    else:return
    keys={lemma(t) for t in w if t not in AUX|PREP|PRON|DET|{'how','many','when','what','which','year','date','of','and','as','there'}}
    if unit:keys.discard(unit)
    if not keys:return
    matches=[]
    for f in chart.facts:
        l=f.literal
        if not val(l,field) or not f.positive:continue
        if val(l,'predicate')!='quantity' or val(l,'unit')!=unit:continue
        clause=chart.clauses[f.site]
        if set(clause.w)&{'but','whereas','while','although','until','instead'}:continue
        terms={lemma(t) for t in clause.w}
        if not keys<=terms:continue
        # Explicit event questions require their actor and object. A number
        # from an adjacent clause cannot independently establish those roles.
        if set(w)&{'did','does','do','had','has','have'}:continue
        matches.append(l)
    if len(matches)==1:
        roles={k[5:]:v for k,v in matches[0].atom.args if k!='role:'+field}
        return 'quantity',field,roles,None
def request(w,chart):
    if w[:3] in (['in','what','year'],['in','which','year'],['on','what','date']):w=w[1:]
    if len(w)<3 or denied(w) or set(w)&{'or','except','least','never','according','possibly','might','may','usually'}:return
    if w[:2] in (['what','color'],['what','colour'],['which','color'],['which','colour']) and w[2] in ('is','was','did','does','has'):
        k=next((j for j in range(3,len(w)) if w[j] in ('before','after','turn','become','originally','now','finally','initially')),len(w))
        s=phrase(w[3:k])
        if usable(s):return 'history',s,'color',w[k:]
    if w[0] in ('where','what','which') and w[1] in ('is','was','are','were'):
        if w[-1] in ('named','called'):return 'name',phrase(w[2:-1]),None,None
        if 'of' in w[3:]:
            i=w.index('of')
            return 'inverse',phrase(w[i+1:]),phrase(w[2:i]),None
        s=phrase(w[2:])
        if not usable(s):return
        if w[0]=='where':return 'location',s,None,None
        return 'definition',s,None,None
    if w[0] in ('what','which') and len(w)>=4 and w[2] in ('contains','includes','surrounds'):
        s=phrase([t for t in w[3:] if t not in ('indirectly','directly')])
        return 'enclosure',s,w[1],w[-1]
    if w[0] in ('what','which') and w[1] in ('is','was') and 'named' in w:return
    if w[0] not in ('what','which','when','where','who','whom','how'):return
    if w[0]=='how' and w[1]!='many':return
    if set(w)&{'before','after','since','only','both','also','again','first','last','most','least','largest','smallest','previously','currently','usually','often','earlier','later','total','combined','altogether','more','fewer'}:return
    num=numeric(w,chart)
    if num:return num
    positions=[j for j,t in enumerate(w) if j and lemma(t) in chart.events and t not in ('is','was','were','did','do','does','has','have','had')]
    if len(positions)!=1:return
    j=positions[0];pred=lemma(w[j])
    if pred in ('say','claim','think','mean','do','can','want',lemma('cause')):return
    aux=next((i for i in range(1,j) if w[i] in ('did','do','does','is','was','were','are','has','have','had')),None)
    role=None;type_=None;args=dict(predicate=pred)
    if w[:2]==['how','many']:
        if not aux or aux<3:return
        args['unit']=lemma(w[aux-1]);role='count'
    elif w[0]=='when' or w[:2] in (['what','year'],['which','year'],['what','date']):role='year' if w[1]=='year' else 'time'
    elif w[0]=='where':role='place'
    elif w[0] in ('who','whom','what','which'):
        if j==1:role='actor'
        elif aux and aux+1<j:role='patient' if w[aux] in ('did','do','does','had','have','has') else 'actor'
        elif aux and aux+1==j:role='patient' if w[aux] in ('is','was','are','were') else 'actor'
        else:role='actor'
        if w[0] in ('which','what') and (aux or j)>1:
            type_=phrase(w[1:aux or j])
            if type_ in ('year','date','time','number','kind','name','type'):return
    if not role:return
    if aux is not None and aux+1<j:
        entity=phrase(w[aux+1:j])
        if not usable(entity):return
        args['patient' if w[aux] in ('was','were','is','are') else 'actor']=entity
    rest=w[j+1:]
    if rest:
        idx=next((i for i,t in enumerate(rest) if t in ('in','on','during','at','with','to','from','by')),len(rest))
        if idx:
            if 'patient' in args or role=='patient':return
            obj=phrase(rest[:idx])
            if not usable(obj):return
            args['patient']=obj
        if idx<len(rest):
            rest=rest[idx:]
            if len(rest)==1 and rest[0]=='by' and role=='actor':pass
            elif len(rest)==1 and rest[0]=='to' and role=='place':pass
            elif len(rest)>1:
                k='time' if date(rest[-1]) else {'by':'actor','with':'partner','from':'origin'}.get(rest[0],'place')
                if k==role or k in args:return
                args[k]=phrase(rest[1:])
            else:return
    if len(args)<2 or role in args:return
    return 'event',role,args,type_


def answer_rule(name,conditions):
    result=literal('relation',predicate='request:binding',subject='question',other=X)
    return Rule('rule:'+name,tuple(conditions),result,1,'definition:'+name)
def alternatives(q,w,choices):
    if not choices or not 2<=len(choices)<=6 or any(len(o)>180 for o in choices):return
    if len(set(map(norm,choices)))!=len(choices) or not all(map(norm,choices)):return
    if denied(w) or set(w)&{'except','false','incorrect','wrong','probably','unlikely','might','would','should','best','infer','inferred','least','most','cannot'}:return
    if len(re.findall(r'_+',q))==1 and w[0] not in ('why','which','how','where','when','what','who'):
        return [re.sub('_+',lambda _:o.strip().rstrip('.'),q).rstrip('. ?')+'.' for o in choices]
    if w[0]=='which' and set(w)&{'true','correct','supported'}:
        if set(w)-{'which','of','the','following','statements','statement','is','true','correct','supported','by','according','to','in','text','passage','story','article','above','this','one','sentence','from','we','can','learn'}:return
        return list(choices)

def statement_rules(chart,hypotheses):
    # Alternatives compile into rule bodies only. Their site numbers have
    # no standing in the passage. Refuse partial parses and lost qualifiers.
    parsed=Chart(list(enumerate(hypotheses,1)))
    rules=[]
    categories=[val(z.literal,'category') for z in chart.facts if z.positive and z.literal.atom.operator=='op:type']
    for i in range(1,len(hypotheses)+1):
        c=parsed.clauses.get(i)
        if not c or len(c.w)>18 or denied(c.w) or set(c.w)&(PRON|MODAL|{'and','or','but','only','always','all','every','never','each','no','more','less','both','also','often','without'}):continue
        for f in parsed.facts:
            if f.site!=i or not f.positive:continue
            l=f.literal
            roles={k[5:]:v for k,v in l.atom.args}
            kind=l.atom.operator[3:]
            if kind=='event':
                if 'actor' not in roles or 'patient' not in roles or 'place' in roles:continue
            elif kind not in ('state','type','relation','designation') or roles.get('predicate')=='quantity':continue
            words={lemma(t) for t in c.w if t[0].isalnum() and t not in DET|AUX|{'by','in','on','at','of'}}
            captured={lemma(t) for term in roles.values() for t in qwords(term)}|set(roles.values())
            if not words<=captured:continue
            result=literal('relation',predicate='request:binding',subject='question',other='alternative:'+str(i))
            def add(tag,*conds):
                key=tag+str(len(rules))
                rules.append(Rule('rule:'+key,tuple(conds),result,1,'definition:'+key))
            add('statement',l)
            if kind=='event' and categories.count(roles['actor'])==1 and c.w[0]=='the':
                add('typed-statement',literal('type',subject=B,category=roles['actor']),literal(kind,**{**roles,'actor':B}))
    return rules
def active_history(chart,v,s,axis,tail):
    records=chart.history[s,axis]
    if not records or len(records)>60:return
    # Replay independent observations at distinct narrative positions. No ambient truth writes.
    m=Machine(policies={axis:None})
    m.entity(s,s);back={}
    for k,val_,sign in records:
        n=m.fact(s,axis,val_,at=k,positive=sign)
        back[n]=k
    cut=m.view(max(back.values()))
    hist=cut.history[s,axis]
    if any(not z.sign for z in hist):return [],'denied observation'
    if not hist:return
    selected=hist[-1];used=[selected]
    if tail[:1] in (['before'],['after']):
        if not tail[-1] or tail[-1] not in COLORS:return
        matches=[j for j,z in enumerate(hist) if z.value==tail[-1]]
        if len(matches)!=1:return [],'ambiguous historical reference'
        i=matches[0];j=i+(-1 if tail[0]=='before' else 1)
        if not 0<=j<len(hist):return [],'missing historical endpoint'
        selected=hist[j];used=[selected,hist[i]]
    elif tail and tail[0] in ('originally','initially'):
        selected=hist[0];used=[selected]
    elif len({z.value for z in hist})>1 and not tail and not any(set(chart.clauses[back[z.n]].w)&{'turned','became','changed'} for z in hist):
        return [],'competing observations'
    ids=sorted(set(back[z.n] for z in used))
    if not evidence(v,ids):return
    return (chart.surface_of(ids,selected.value),ids,dict(kind='history',rules=['active observation history'],
        axis=axis,changes=[(back[z.n],z.value) for z in hist],inferred=len(ids)>1))

def query(chart,w,req,view):
    mode,s,a,t=req
    rules=[];source=chart.facts
    def add(name,*conds):rules.append(answer_rule(name,conds))
    if mode=='recovery':rules=a
    if mode=='history':return active_history(chart,view,s,a,t)
    if mode=='linked-state':
        add('participant-state',literal('event',predicate=a,actor=t,patient=s),
            literal('state',subject=s,dimension='color',value=X))
    if mode=='linked-place':
        add('shared-actor',literal('event',predicate=a,actor=B,patient=s),
            literal('event',predicate=t,actor=B,place=X))
    if mode=='alternatives':rules=statement_rules(chart,a)
    if mode=='quantity':add(mode,literal('relation',**a,**{s:X}))
    if mode=='enclosure':
        if t!='indirectly':return
        add('spatial-containment',literal('relation',subject=s,predicate='in',other=B),
            literal('relation',subject=B,predicate='in',other=X))
    if mode=='location':add('location',literal('relation',subject=s,predicate='in',other=X))
    if mode=='name':add('designation',literal('designation',subject=s,name=X))
    if mode=='definition':
        add('type',literal('type',subject=s,category=X))
        add('designation',literal('designation',subject=s,name=X))
    if mode=='inverse':
        if a=='name':add('designation',literal('designation',subject=s,name=X))
        else:add('role-of',literal('relation',subject=X,predicate=a,other=s))
    if mode=='event':
        arg={**a,s:X}
        conds=[]
        if t:
            if len(t.split())>3:return
            conds=[literal('type',subject=X,category=t)]
        add('typed-event' if t else 'event-projection',literal('event',**arg),*conds)
        if hasattr(chart,'references'):
            from binding6 import rules_for
            rules_for(chart,req,add)
        for role in ('actor','patient'):
            if role in a and any(z.literal.atom.operator=='op:designation' and val(z.literal,'subject')==a[role] for z in source):
                add('designation-event',literal('designation',subject=a[role],name=A),literal('event',**{**arg,role:A}),*conds)
        if s=='actor' and not t and 'patient' in a:
            # Explicit exact-role denials cannot license an affirmative answer.
            bad=[x for x in source if not x.positive and x.literal.atom.operator=='op:event' and all(val(x.literal,k)==v for k,v in a.items())]
            if bad and not any(x.positive and x.literal.atom.operator=='op:event' and all(val(x.literal,k)==v for k,v in a.items()) for x in source):
                return [],'negative evidence'
    if not rules or not source or len(source)>160:return
    at=timepoint(0,'s');context='ctx:reading'
    facts=[Evidence('e:'+str(i),Literal(z.literal.atom,z.positive),context,Validity(at),at,'source:passage','placement:reading',mode='attributed') for i,z in enumerate(source)]
    projection=project(facts,rules,context,at,at,1)
    if not projection.complete:return
    proofs=[x for x in projection.proofs if x.rule_ref and val(x.conclusion,'predicate')=='request:binding']
    if hasattr(chart,'references'):
        proofs=[p for p in proofs if not val(p.conclusion,'other').startswith(('mention:','nominal:'))]
        if any(p.rule_ref.startswith('rule:definite-description') for p in proofs):
            proofs=[p for p in proofs if not (p.rule_ref=='rule:event-projection' and val(p.conclusion,'other') in chart.descriptions)]
    values={val(x.conclusion,'other') for x in proofs}
    if not values:return
    if len(values)!=1:return [],'competing bindings'
    result=next(iter(values))
    if not usable(result) or result==s and mode=='enclosure':return
    p=min(proofs,key=lambda x:len(x.premises))
    # Inspect the selected premise literals again; a signed conflict remains unresolved.
    ids=[];facts=[]
    for premise in p.premises:
        if projection.status(premise.atom)!='supported':return [],'conflicting evidence'
        match=[x for x in source if x.positive and x.literal==premise]
        if not match:return
        z=match[0];ids.append(z.site)
        facts.append(dict(site=z.site,operator=premise.atom.operator,roles=dict(premise.atom.args)))
    ids=sorted(set(ids))
    if not ids or not evidence(view,ids):return
    if mode=='alternatives':result=t[int(result.split(':')[1])-1]
    return chart.surface_of(ids,result),ids,dict(kind=mode,rules=[p.rule_ref],support=facts,
        inferred=len(p.premises)>1,reading='attributed',proof=p.ref)

def historic(v,w,scope,source):
    # Retention and repetition are labelled endpoints, never continuous-world guarantees.
    if scope!='local' or source is not None:return
    if w[:3]==['how','often','did'] and 'after' in w and w[-1] in ('hours','hour','steps','step') and w[-2].isdigit():
        k=w.index('after')
        if k<5 or w[k-3:k]!=['stay','the','same']:return
        axis=phrase(w[3:k-3]);age=int(w[-2])
        if not axis or age<=0:return
        if ' of ' in axis:
            axis,s=axis.split(' of ',1)
            pairs=v.comparisons(s,axis,age)
            if not pairs:return [],'no historical comparisons at that lag'
            yes,no,p=v.estimate(s,axis,age)
            sites=sorted({n for same,ids in pairs for n in ids})
            return f'{yes} of {yes+no}',sites,dict(kind='comparisons',rules=['independent observed endpoints'],
                subject=s,axis=axis,age=age,same=yes,different=no,posterior=float(p),inferred=True)
        yes,no,p=v.retention(axis,age)
        if not yes+no:return [],'no historical comparisons at that lag'
        return f'{yes} of {yes+no}',[],dict(kind='retention',rules=['origin-deduplicated retention'],axis=axis,
            age=age,same=yes,different=no,posterior=float(p),inferred=True)
    if len(w)>5 and w[:2] in (['what','was'],['what','is']) and 'of' in w and w[-1] in ('before','originally','initially','now','previously'):
        i=w.index('of');s=phrase(w[i+1:-1]);axis=phrase(w[2:i])
        hist=[x for x in v.history.get((s,axis),()) if x.sign and x.e['meta'].get('purpose')!='training']
        if not hist:return
        if len({z.e['at'] for z in hist})!=len(hist):return [],'history has competing values'
        if w[-1] in ('before','previously') and len(hist)<2:return [],'missing earlier state'
        item=hist[-1] if w[-1]=='now' else hist[-2] if w[-1] in ('before','previously') else hist[0]
        if v.ask(s,axis).value is None:return [],'unsettled state'
        return item.value,sorted(set(item.decision.deps)|set(hist[-1].decision.deps)),dict(kind='journal',axis=axis,
            rules=['ordered native state history'],inferred=True)
def solve(v,w,scope,source,docs,q='',choices=None,connected=False,aliases=None,recover=False,domain=None,reviews=None,*,repair=False,cut_data=None):
    if not docs:return historic(v,w,scope,source),dict(path='journal')
    if len(docs)!=1:return None,dict(path='mixed documents')
    hypotheses=alternatives(q,w,choices)
    if not hypotheses and (w[0] not in ('what','which','where','how','who','whom','when','on','in') or w[0]=='how' and w[1:2]!=['many'] or set(w)&{'owns','own','loan','borrowed','owner'}):
        return None,dict(path='specialist')
    ev=next(iter(docs.values()))
    rows=[(e['id'],e['raw']) for e in ev]
    if len(rows)>80 or sum(len(t) for _,t in rows)>6500:return None,dict(path='budget')
    chart=Chart(rows)
    if cut_data is not None:cut_data['chart']=chart
    # A noun head can constrain an event role. A definition needs an
    # independently predicated assertion, never a type from the noun itself.
    definition=w[0] in ('what','which') and len(w)>1 and w[1] in ('is','was','are','were')
    active=connected and not definition and not hypotheses and w[0] in ('who','what','which','where','whom')
    if active:
        from binding6 import enrich,adjusted
        enrich(chart)
        chart.direct=set(chart.events)
        chart.events.update(a for a,(b,_) in (aliases or {}).items() if b in chart.direct)
    req=('alternatives',None,hypotheses,choices) if hypotheses else request(w,chart)
    tags=None
    if active:req,tags=adjusted(chart,req,w,aliases or {})
    stats=dict(path='chart',parsed=len(chart.clauses),facts=len(chart.facts),
        operators=sorted({x.literal.atom.operator for x in chart.facts}),request=req[0] if req else None)
    result=query(chart,w,req,v) if req else None
    if not result and connected and recover and not hypotheses and not definition and (not req or req[0]=='event'):
        from interpretation7 import resolve
        result=resolve(chart,rows,w,req,v,stats,scope,domain,reviews)
    if repair and connected and not hypotheses and not definition and (not result or len(result)==2) and not tags:
        from roles8 import recover as complete_roles
        proposal=complete_roles(chart,w,req,v,stats,result)
        if proposal:result=proposal
    if active and req and req[0] in ('linked-state','linked-place') and (not result or len(result)==2):
        result=[],'missing intermediate'
    if active and not result and not req and w[:2]==['what','did'] and len(w)>3 and phrase(w[2:-1]) in chart.types and lemma(w[-1]) not in chart.events:
        result=[],'missing predicate'
    if active and not result and not req and w[:2]==['what','did'] and len(w)>3 and len(rows)==1:
        # An isolated pronoun cannot identify a named participant in the question.
        for clause in chart.clauses.values():
            if clause.w[0] in ('he','she','they') and not set(w[2:-1])&PRON and any(
                  dep=='ROOT' and lemma(clause.w[i])==lemma(w[-1]) for i,dep in enumerate(clause.dep)):
                result=[],'missing argument'
    if active:
        stats.update(references=len(chart.references),types=len(chart.types),request_roles=str(req)[:360])
    if tags and result and len(result)==3:result[2]['reviewed']=tags
    if not result and req and req[0]=='enclosure' and req[-1]=='indirectly':
        result=[],'missing intermediate'
    if not result and len(rows)<=4 and sum(len(c.w) for c in chart.clauses.values())<=32 and not chart.unknown and not any(denied(c.w) for c in chart.clauses.values()):
        if req and req[0]=='event' and req[1]=='count' and 'actor' in req[2] and any(
                val(z.literal,'predicate')==req[2]['predicate'] and val(z.literal,'unit')==req[2]['unit'] and
                val(z.literal,'actor') and val(z.literal,'actor')!=req[2]['actor'] for z in chart.facts):
            result=[],'missing argument'
        # Demand the requested partner in short, fully parsed simple event records.
        if req and req[0]=='event' and (req[3] or req[1] in ('actor','patient')) and chart.events:
            result=[],'missing argument'
        elif not req and w[0]=='who' and len(w)>=3 and w[1] not in AUX and chart.events and w[1].endswith('ed'):
            result=[],'missing predicate'
        elif not req and w[:2]==['what','did'] and any(z.literal.atom.operator=='op:designation' and val(z.literal,'subject')==phrase(w[2:-1]) for z in chart.facts):
            result=[],'missing predicate'
    if result and len(result)==2:
        stats['unresolved']=result[1]
        if result[1] in ('competing bindings',):return None,stats
    return result,stats
