"""Document-local mention anchors and evidence-preserving argument joins."""
from collections import defaultdict
from alignment import DET,PRON,AUX,MODAL,denied,qwords
from dependency5 import lemma
from grounded5 import Assertion,literal,val,label,usable,X,A,B,phrase,scope_safe

def boundary(value,span,proof):
    # A typed answer may omit the category already supplied by the question.
    if not span or proof.get('rules')!=['rule:typed-event']:return value
    categories=[p['roles'].get('role:category') for p in proof['support']]
    for category in filter(None,categories):
        if label(value)==label(span)+' '+category and label(span):
            proof['full_binding']=value
            return span
    return value

def enrich(chart):
    chart.references={}
    chart.descriptions=defaultdict(set)
    chart.nominal={}
    prior=[]
    def add(site,kind,**roles):
        fact=Assertion(site,literal(kind,**roles))
        if fact not in chart.facts:chart.facts.append(fact)
    def typed(site,entity,kind):
        if entity and kind and entity!=kind:
            add(site,'type',subject=entity,category=kind)
    def term(c,i,det=False):
        raw=c.chunk(i,det);name=label(raw)
        if usable(name):chart.surface[c.site,name]=raw;return name
    for site,c in chart.clauses.items():
        w=c.w
        if not scope_safe(c) or denied(w) or set(w)&{'neither','nor','no','without','will','cannot','unless','possibly'}:
            prior=[];continue
        # Only singular named mentions in live records can anchor he/she.
        names=set()
        for i,t in enumerate(c.tag):
            if t=='NNP' and c.dep[i] not in ('compound','amod','poss','npadvmod'):
                n=label(c.chunk(i))
                if usable(n):names.add(n)
        for j,tag in enumerate(c.dep):
            if tag not in ('ROOT','conj') or not c.tag[j].startswith('V'):continue
            subj=c.child(j,'nsubj','nsubjpass')
            if subj is None or c.child(subj,'conj','cc') is not None:continue
            pred=lemma(w[j]);obj=c.child(j,'dobj','obj')
            if obj is not None and c.child(obj,'conj','cc') is not None:continue
            if w[subj] in ('he','she') and c.dep[subj]=='nsubj' and pred!='be':
                recent=[(k,n) for k,n in prior if 0<site-k<=3]
                if len({n for _,n in recent})!=1:continue
                previous,referent=recent[-1]
                marker='mention:'+str(site)+'/'+str(subj)
                args=dict(actor=marker,predicate=pred)
                if obj is not None:
                    patient=term(c,obj,True)
                    if not patient:continue
                    args['patient']=patient
                loc=c.prep(j,'at','in','to')
                if loc is not None:
                    place=term(c,loc)
                    if place:args['place']=place
                if len(args)<3:continue
                chart.references[marker]=referent
                add(previous,'designation',subject=marker,name=referent)
                add(site,'event',**args);chart.events.add(pred)
                continue
            if not usable(w[subj]):continue
            event_rows=[{k[5:]:v for k,v in f.literal.atom.args} for f in chart.facts if
                        f.site==site and f.positive and f.literal.atom.operator=='op:event' and val(f.literal,'predicate')==pred]
            if len(event_rows)>1:
                side='patient' if c.dep[subj]=='nsubjpass' else 'actor'
                event_rows=[d for d in event_rows if d.get(side)==label(c.chunk(subj))]
            if len(event_rows)==1:
                existing=event_rows[0]
                if pred in {lemma('connect'),lemma('link'),lemma('associate')} and existing.get('patient'):
                    k=c.prep(j,'with')
                    if k is not None:
                        if w[k] in ('concept','idea','notion','principle') and c.prep(k,'of') is not None:k=c.prep(k,'of')
                        side=term(c,k)
                        if side:
                            add(site,'event',**{**existing,'partner':side})
                            add(site,'event',**{**existing,'patient':side,'partner':existing['patient']})
                for prep in ('between','through','past','across','along','under','over','behind','inside'):
                    k=c.prep(j,prep)
                    if k is not None and c.child(k,'conj','cc') is None:
                        complement=term(c,k)
                        if complement:add(site,'event',**{**existing,'via_'+prep:complement})
                # A stated instrument is distinct from an unqualified adjunct.
                for p in c.children[j]:
                    if w[p]!='by' or w[p+1:p+2]!=['using']:continue
                    k=c.child(p+1,'dobj','obj')
                    if k is not None and 'partner' not in existing:
                        instrument=term(c,k)
                        if instrument:
                            add(site,'event',**existing,partner=instrument)
                            if len(instrument.split())>1 and c.tag[k]=='NNP':
                                add(site,'event',**existing,partner=w[k])
            for i in (subj,obj):
                if i is None:continue
                n=label(c.chunk(i))
                if not usable(n):continue
                appos=c.child(i,'appos')
                if appos is not None and c.tag[appos] in ('NN','NNS') and c.tag[i]=='NNP':
                    typed(site,n,label(c.chunk(appos)))
                if c.tag[i] not in ('NN','NNS','NNP','NNPS'):continue
                role='actor' if i==subj and c.dep[subj]=='nsubj' else 'patient'
                if len(event_rows)==1 and existing.get(role)==n:
                    # Preserve both modifiers in "the northern and southern towns".
                    if i>=3 and w[i-2]=='and' and c.tag[i-1].startswith(('JJ','NNP')) and c.tag[i-3].startswith(('JJ','NNP')):
                        raw=c.raw[c.ms[i-3].start():c.ms[i].end()]
                        joined=label(raw)
                        chart.surface[site,joined]=raw
                        add(site,'event',**{**existing,role:joined});typed(site,joined,w[i])
                    # Resolve a quantity expressed as the complement of a nominal.
                    k=c.prep(i,'of')
                    if k is not None and c.child(k,'nummod') is not None and c.child(k,'conj','cc') is None:
                        measure=term(c,k)
                        if measure and measure!=n:
                            marker='nominal:'+str(site)+'/'+str(i)
                            chart.nominal[marker]=(site,n,measure)
                            add(site,'designation',subject=marker,name=measure)
                            typed(site,measure,n)
                            add(site,'event',**{**existing,role:marker})
                if i>0 and w[i-1]=='the':
                    chart.descriptions[n].add(site)
                # A head inside a longer noun phrase supplies a type in that phrase.
                # Retain both conjuncts instead of treating the last one as the entity.
                if len(n.split())>1 and c.child(i,'conj','cc') is None:
                    start=i-len(n.split())+1
                    if start>=2 and w[start-1]=='and':continue
                    typed(site,n,w[i])
                    if c.tag[i]=='NNS':typed(site,n,lemma(w[i]))
                    if len(n.split())>=3 and c.tag[i-1]=='NNP' and len(event_rows)==1 and existing.get(role)==n:
                        raw=c.raw[c.ms[start].start():c.ms[i-1].end()]
                        entity=label(raw)
                        if entity and entity!=w[i-1]:
                            chart.surface[site,entity]=raw
                            typed(site,entity,w[i]+' of '+w[i-1])
                            add(site,'event',**{**existing,role:entity})
                part=c.prep(i,'of')
                if part is None or w[i]!=n or c.tag[part]!='NNP':continue
                # Proper names introduced by a conventional geographic classifier.
                if n not in ('city','town','village','county','island','state','province','kingdom','district','region','country','municipality'):continue
                named=term(c,part)
                if named:
                    marker='nominal:'+str(site)+'/'+str(i)
                    chart.nominal[marker]=(site,n,named)
                    add(site,'designation',subject=marker,name=named)
                    typed(site,named,n)
                    for fact in list(chart.facts):
                        z=fact.literal
                        if fact.site!=site or z.atom.operator!='op:event' or val(z,'predicate')!=pred:continue
                        role='actor' if i==subj and c.dep[subj]=='nsubj' else 'patient'
                        if val(z,role)!=n:continue
                        args={k[5:]:v for k,v in z.atom.args};args[role]=marker
                        add(site,'event',**args)
        for n in names:
            prior.append((site,n))
        if len(names)>1 or 'and' in w and names:prior.append((site,'ambiguous:'+str(site)))
    chart.types=defaultdict(set)
    for fact in chart.facts:
        if fact.positive and fact.literal.atom.operator=='op:type':
            chart.types[val(fact.literal,'category')].add(val(fact.literal,'subject'))

def rules_for(chart,req,add):
    _,role,args,kind=req
    event=lambda **x:literal('event',**x)
    terms={**args,role:X}
    typed=[literal('type',subject=X,category=kind)] if kind else []
    if role=='actor' and chart.references:
        add('reference',event(**{**terms,'actor':A}),literal('designation',subject=A,name=X),*typed)
    if chart.nominal and kind:
        for marker,(_,noun,name) in chart.nominal.items():
            if noun==kind:
                add('classified-name',event(**{**terms,role:marker}),literal('designation',subject=marker,name=X),*typed)
    if role=='actor' and not kind:
        for noun in chart.descriptions:
            if len(chart.types[noun])!=1:continue
            add('definite-description',event(**{**terms,'actor':noun}),literal('type',subject=X,category=noun))
    for source in ('actor','patient'):
        if source not in args:continue
        n=args[source]
        if len(chart.types[n])==1:
            cls=literal('type',subject=B,category=n)
            add('participant-by-type',cls,event(**{**terms,source:B}),*typed)
            if source=='actor' and chart.references:
                add('reference-by-type',cls,literal('designation',subject=A,name=B),event(**{**terms,source:A}),*typed)
        if source=='actor' and n in chart.references.values():
            add('resolved-participant',literal('designation',subject=A,name=n),event(**{**terms,source:A}),*typed)
def adjusted(chart,req,w,aliases):
    if not denied(w) and not set(w)&(MODAL|{'or','except','unless','only','never'}):
        if w[:3]==['what','color','was'] and 'that' in w:
            i=w.index('that')
            if i>=4 and i+3==len(w):
                return ('linked-state',phrase(w[3:i]),lemma(w[-1]),w[-2]),None
        if w[:5]==['where','did','the','person','who'] and len(w)>=8:
            left=lemma(w[5]);right=lemma(w[-1])
            return ('linked-place',phrase(w[6:-1]),left,right),None
    if not req or req[0]!='event':return req,None
    _,role,args,kind=req
    tag=None
    if args['predicate'] in aliases and args['predicate'] not in chart.direct:
        mapped,tags=aliases[args['predicate']]
        if role not in ('actor','patient') or len(args)!=2:return None,None
        if not any(z.literal.atom.operator=='op:event' and val(z.literal,'predicate')==mapped and val(z.literal,'actor') and val(z.literal,'patient') for z in chart.facts):return None,None
        args=dict(args,predicate=mapped);tag=tags
    if kind and kind not in chart.types and lemma(kind) in chart.types:
        kind=lemma(kind)
    if role=='actor' and 'patient' in args:
        p=args['patient'].split()
        if len(p)>1 and p[0] in ('between','through','past','across','along','under','over','behind','inside'):
            args=args.copy();args.pop('patient');args['via_'+p[0]]=phrase(p[1:])
    return ('event',role,args,kind),tag
