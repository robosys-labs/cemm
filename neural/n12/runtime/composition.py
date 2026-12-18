"""Clause-local joins on live U3 role bindings. No persisted world or answer state."""
from dataclasses import dataclass
from itertools import groupby
from collections import defaultdict
from language import DET,tokenize
from frames import (_ADJUNCT,_BOUNDARY,_COP,_JOIN,_MASK,_PRONOUN,_fold,_frame,role_goal)
from warrants import Proof
from nucleus.validation import unify
from alignment import key as lemma, date
from prose import tag,irregular

_SPATIAL={'in','at','inside','on','beside','near','under','above','outside','behind'}
# Only explicitly symmetric relations admit the reverse orientation.
_LINKS={'next to':'adjacent','beside':'adjacent','adjacent to':'adjacent',
        'across from':'opposite','across the street from':'opposite','opposite':'opposite',
        'in':'in','inside':'in','near':'near','above':'above','below':'below','under':'below'}
_SYMMETRIC={'adjacent','opposite','near'}
_COLOURS=set('blue green red yellow pink purple gold silver black white orange brown grey gray violet indigo cyan magenta turquoise lilac beige'.split())
_PROPERTIES={'color':_COLOURS,'colour':_COLOURS,'size':set('large small big tiny medium huge'.split()),
             'shape':set('square round circular oval triangular rectangular'.split())}
def link_start(seq):
    for i in range(min(4,len(seq)),0,-1):
        form=' '.join(seq[:i])
        if form in _LINKS:return _LINKS[form],i
    return None,0
_TARGET=_SPATIAL|{'to','into','onto'}
_PARTICLE={'up','down','out','off'}
_INSERT={lemma(x) for x in ('put','place','pack','insert','drop','load','store','hide')}
def _surface(s,lex,requested):
    frame=_frame(s,lex)
    if frame:return frame
    n=len(s)
    for k in range(1,n-1):
        token,after=s[k:k+2]
        if token in ('hold','holds','held'):
            return 'custodian',dict(value=(0,k),subject=(k+1,n))
        if token in ('belongs','belong','belonged') and after=='to':
            return 'owner',dict(subject=(0,k),value=(k+2,n))
        if token in _COP and after in _SPATIAL:
            return 'location',dict(subject=(0,k),value=(k+2,n),marker=(k+1,k+2))
        if token in _COP:
            if s[k+1:k+4] in (['the','owner','of'],['the','holder','of']) and k+4<n:
                return ('owner' if s[k+2]=='owner' else 'custodian'),dict(subject=(k+4,n),value=(0,k))
            relation,extent=link_start(s[k+1:])
            if relation:
                return 'location',dict(subject=(0,k),value=(k+1+extent,n),marker=(k+1,k+1+extent))
            if after=='the' and k+2<n:
                stop=next((j for j in range(k+2,n) if s[j]=='of'),n)
                if stop>k+2:return 'designation',dict(subject=(0,k),value=(k+2,stop))
            if k+2==n:return 'attribute',dict(subject=(0,k),value=(k+1,n))
    # A transitive occurrence can have an item and an optional spatial adjunct.
    # Keep the particle on the operation so a different action cannot lend a destination.
    for k in range(1,n-1):
        head=lemma(s[k])
        if head not in requested and not (tag(s[k])==19 or s[k] in irregular or s[k]=='put'):continue
        start=k+1
        if s[start] in _PARTICLE:
            head+=' '+s[start]
            start+=1
        cut=next((j for j in range(start,n) if s[j] in _TARGET),n)
        if start>=cut:continue
        args=dict(actor=(0,k),item=(start,cut))
        if cut<n:args.update(marker=(cut,cut+1),destination=(cut+1,n))
        return 'event '+head,args


@dataclass(frozen=True,slots=True)
class Port:
    key:tuple
    label:str
    l:int
    r:int
    site:int

def _name(tokens):
    return ' '.join(tokens[1:] if len(tokens)>1 and tokens[0] in DET else tokens)

def _occurrences(view,words,scope,lex,identity,requested):
    """Yield (operation, ports, provenance). Anaphora requires a unique adjacent witness."""
    persons={'actor','to','value'}
    previous={}
    before={}
    for site,whole in groupby(words,key=lambda w:w.site):
        event=view.decisions[site].event
        if event['meta']['scope']!=scope:return
        if (not event['positive'] or event['guard'] or event['raw'].rstrip().endswith('?')
            or any(mark in event['raw'] for mark in ('“','”','"'))
            or 'branch' in view.decisions[site].reasons):continue
        prior=previous if previous.get('site')==site-1 else {}
        previous={'site':site,'item':{},'person':{}}
        for clause,grp in groupby(whole,key=lambda w:w.clause):
            row=list(grp)
            if row[0].form in _JOIN:row=row[1:]
            s=[w.form for w in row]
            if not s or _MASK.intersection(s) or any(
                    x in _JOIN or x.endswith("n't") for x in s):continue
            s,row=_fold(s,lex,row)
            frame=_surface(s,lex,requested)
            if not frame:continue
            op,slots=frame
            ports={}
            support={site:None}
            for k,(a,b) in slots.items():
                if k=='marker':
                    label=' '.join(s[a:b])
                    ports[k]=Port(('marker',label),label,row[a].i,row[b-1].i,site)
                    continue
                if b-a>1 and s[a] in DET:a+=1
                if b==len(s) and b>a+1 and s[b-1] in _ADJUNCT:b-=1
                if not 1<=b-a<=5 or any(x in _BOUNDARY or x in ('in','at','then','with') for x in s[a:b]):break
                name=' '.join(s[a:b])
                if name in _PRONOUN:
                    typ='item' if name=='it' else 'person' if name in ('he','she','him','her') else None
                    candidates=prior.get(typ,{})
                    if len(candidates)!=1 or (typ=='item' and k not in ('subject','item','actor')):break
                    if before.get('site')==site-2 and set(before.get(typ,{}))-candidates.keys():break
                    mention,deps=next(iter(candidates.values()))
                    if k=='actor' and typ=='item' and op!='move':break
                    if typ=='person' and (k=='item' or (k=='subject' and op!='location')):break
                    support.update(dict.fromkeys(deps))
                else:
                    key=identity(name)
                    if key is None:break
                    mention=Port(key,name,row[a].i,row[b-1].i,site)
                ports[k]=mention
            else:
                for k,m in ports.items():
                    typ=('item' if k=='item' or op in ('owner','custodian') and k=='subject' else
                         'person' if k in persons and op not in ('location','designation','attribute') and not
                         (k=='to' and op in ('move','place')) else None)
                    if typ:previous[typ][m.key]=(m,tuple(support))
                yield op,ports,tuple(support)
        before=prior

def relations(facts):
    for op,p,ids in facts:
        if op=='owner':yield op,p['value'],p['subject'],ids
        if op=='designation':yield op,p['value'],p['subject'],ids
        if op=='attribute':
            for prop,domain in _PROPERTIES.items():
                if p['value'].label in domain:yield prop,p['subject'],p['value'],ids
        if op=='location' and 'marker' in p:
            k=_LINKS.get(p['marker'].label)
            if k:
                yield k,p['subject'],p['value'],ids
                if k in _SYMMETRIC:yield k,p['value'],p['subject'],ids

def named_roles(view,ws,scope,proofs):
    """Retain the source of both a definite designation and its event."""
    if not any(p.role=='actor' and p.l and ws[p.l-1].form=='the' for p in proofs):return proofs
    def identity(name):
        keys=view.resolve(name,scope)
        if len(keys)<2:return ('entity',keys[0]) if keys else ('name',name)
    _,lex=role_goal(view,[],scope)
    edges=list(relations(_occurrences(view,ws,scope,lex,identity,set())))
    out=[]
    for p in proofs:
        if p.role!='actor' or not p.l or ws[p.l-1].form!='the':
            out.append(p)
            continue
        who=identity(' '.join(w.form for w in ws[p.l:p.r+1]))
        names=[(z[0],ids) for z,ids in unify(edges,[('designation',who,0)]) if ids[0]<p.sites[0]]
        if not names:out.append(p)
        for person,ids in names:
            out.append(Proof(person.l,person.r,p.role,ids+p.sites,'composition','designation + '+p.relation,p.anchors))
    return out

def compose_checks(view,words,question,scope='local',frontier=None):
    """Return supported bindings, whether the query requires a path, and list semantics."""
    q=tokenize(question)
    if len(q)<3:return [],False,False
    goal,lex=role_goal(view,q,scope)
    where=q[0]=='where' and q[1] in ('is','was','did')
    inverse=q[:2] in (['who','owns'],['who','owned']) and any(x in _SPATIAL for x in q[2:])
    possessed=next((i for i in range(3,len(q)-1) if q[i].endswith("'s")),0) if q[0] in ('which','what') else 0
    container=q[0]=='who' and 'containing' in q[3:]
    plural=q[:2] in (['what','does'],['what','did']) and q[-1]=='own'
    cop=q[0] in ('what','which') and len(q)>4 and q[2] in _COP
    spatial,nlink=link_start(q[3:]) if cop else (None,0)
    nested=cop and q[-1] in ('in','inside') and not spatial
    attr=cop and q[1] in _PROPERTIES and q[3].endswith("'s")
    if not (goal or where or inverse or plural or possessed or container or spatial or nested or attr):return [],False,False
    docs={(view.rows[w.site]['source'],view.rows[w.site]['meta']['doc']) for w in words}
    if len(docs)!=1:return [],True,False
    def identity(name):
        if not name or name in _PRONOUN:return
        hits=view.resolve(name,scope)
        if len(hits)<2:return ('entity',hits[0]) if hits else ('name',name)
    requested=({lemma(q[possessed-1])} if possessed else {lemma(q[1])} if container else set())
    facts=list(_occurrences(view,words,scope,lex,identity,requested))
    owner=defaultdict(set)
    for op,ports,ids in facts:
        if op=='owner':owner[ports['subject'].key].add(ports['value'].key)
    def match(op,**filters):
        for verb,slots,ids in facts:
            if verb==op and all(k in slots and slots[k].key==key for k,key in filters.items()):
                yield slots,ids
    hits=[]
    def add(term,role,relation,anchors,*links):
        sites=tuple(dict.fromkeys([term.site]+[i for support in links for i in support]))
        hits.append(Proof(term.l,term.r,role,sites,'composition',relation,tuple(anchors)))
    def qualifier(tokens):
        phrase=_name(tokens).split()
        if len(phrase)>1 and phrase[0].endswith("'s"):
            return identity(phrase[0][:-2]),identity(_name(phrase[1:]))
    def possession(owner_id,obj_id):
        if len(owner[obj_id])==1:
            yield from match('owner',value=owner_id,subject=obj_id)
    if attr or spatial or nested:
        edges=list(relations(facts))
        goals=[]
        if attr:
            prop='color' if q[1]=='colour' else q[1]
            goals=[('owner',identity(q[3][:-2]),1),(prop,1,0)]
            obj=identity(_name(q[4:]))
        elif nested:
            obj=identity(_name(q[3:-1]))
            goals=[('in',obj,1),('in',1,0)]
        elif spatial:
            rest=q[3+nlink:]
            if rest and rest[0]=='both' and 'and' in rest:
                k=rest.index('and')
                goals=[(spatial,0,identity(_name(rest[1:k]))),(spatial,0,identity(_name(rest[k+1:])))]
            elif rest:goals=[(spatial,0,identity(_name(rest)))]
        for values,ids in unify(edges,goals):
            if attr and values[1].key!=obj:continue
            if nested and len({values[0].key,values[1].key,obj})!=3:continue
            add(values[0],'value' if attr else 'location' if nested else 'subject',
                ' + '.join(g[0] for g in goals),[v.label for i,v in values.items() if i],ids)
        if hits or attr or nested or (spatial and any(k in _SYMMETRIC for k,*_ in edges)):
            return hits,True,False
    if possessed and q[possessed-1] not in _COP|{'did','do','does','of','is','was','in'}:
        # A bare head can refine a unique full nominal under one owner.
        # It cannot turn one modified referent into a different one.
        who=identity(q[possessed][:-2])
        kind=_name(q[possessed+1:])
        actor_kind=_name(q[1:possessed-1])
        ref=[(p,d) for p,d in match('owner',value=who)
             if p['subject'].key==identity(kind) or p['subject'].label.endswith(' '+kind)]
        if len({p['subject'].key for p,d in ref})==1:
            for p,deps in ref:
                obj=p['subject']
                if len(owner[obj.key])!=1:continue
                for action,ids in match('event '+lemma(q[possessed-1]),item=obj.key):
                    actor=action['actor']
                    if not (actor.label==actor_kind or actor.label.endswith(' '+actor_kind)):continue
                    add(actor,'actor','owner + '+q[possessed-1],[p['value'].label,obj.label],ids,deps)
        if ref or (actor_kind and any(v=='owner' and p['value'].key==who for v,p,_ in facts)):
            return hits,True,False
    if container:
        link=q.index('containing',3)
        end=next((j for j in range(link+1,len(q)) if q[j] in _TARGET),len(q))
        bag=identity(_name(q[2:link]))
        item=identity(_name(q[link+1:end]))
        for op,p,deps in facts:
            static=op=='location' and p['subject'].key==item and p['value'].key==bag
            placed=(op.startswith('event ') and op[6:] in _INSERT and 'destination' in p
                    and p['destination'].key==bag and p['item'].key==item)
            if not (static or placed) or p['marker'].label not in ('in','inside','into'):continue
            filters=dict(item=bag)
            if end<len(q):filters.update(marker=('marker',q[end]),destination=identity(_name(q[end+1:])))
            for action,ids in match('event '+lemma(q[1]),**filters):
                # A containment witness must still apply at dispatch. With
                # unknown intervening operations there is no persistence proof.
                if ids[0]!=deps[0]+1:continue
                add(action['actor'],'actor','containment + '+q[1],[_name(q[2:link]),_name(q[link+1:end])],ids,deps)
        return hits,True,False
    if plural:
        for p,ids in match('owner',value=identity(_name(q[2:-1]))):
            add(p['subject'],'subject','owner',[p['value'].label],ids)
        return hits,True,True
    if inverse:
        cut=next(i for i in range(2,len(q)) if q[i] in _SPATIAL)
        obj=identity(_name(q[2:cut]))
        if len(owner[obj])==1:
            for p,ids in match('owner',subject=obj):
                for loc,other in match('location',subject=obj,marker=('marker',q[cut]),value=identity(_name(q[cut+1:]))):
                    add(p['value'],'value','owner + location',[p['subject'].label,loc['value'].label],ids,other)
        return hits,True,False
    if where and q[1]=='did' and len(q)>=5 and not _TARGET.intersection(q[3:]):
        # Bind a transitive location to this predicate only. Neither an
        # earlier acquisition nor an unrelated event lends its location.
        required=False
        for i in range(3,len(q)-1):
            j=i+1+int(q[i+1] in _PARTICLE)
            predicate='event '+' '.join([lemma(q[i]),*q[i+1:j]])
            actor,item=identity(_name(q[2:i])),identity(_name(q[j:]))
            if not actor or not item:continue
            for op,p,ids in facts:
                if not op.startswith('event '):continue
                bound=p['actor'].key==actor and p['item'].key==item
                required|=bound or (op==predicate and (p['actor'].key==actor or p['item'].key==item))
                if not bound or op!=predicate:continue
                dest=p.get('destination')
                if dest and not any(date(x) for x in dest.label.split()):
                    add(dest,'location',op,[p['actor'].label,p['item'].label],ids)
            if any(lemma(w.form)==lemma(q[i]) and w.i+1<len(words) and
                   words[w.i+1].form=='it' for w in words):required=True
        if required:return hits,True,False
    if where:
        move=q[1]=='did' and lex.get(q[-1])=='move'
        target=q[2:-1] if move else q[2:]
        def destinations(subject,anchors,*links):
            slots={'actor':subject} if move else {'subject':subject}
            role='to' if move else 'value'
            for loc,ids in match('move' if move else 'location',**slots):
                add(loc[role],'to' if move else 'location',anchors[0]+' + '+('move' if move else 'location'),
                    anchors[1:],ids,*links)
        full=_name(target).split()
        if not move and 'that' in full and full.index('that')<len(full)-2:
            # Intersect the relative event and the location on the same item.
            cut=full.index('that')
            obj=identity(_name(full[:cut]))
            person=full[cut+1:-1]
            for event,ids in match('event '+lemma(full[-1]),item=obj):
                actor=event['actor']
                if actor.key==identity(' '.join(person)):
                    destinations(obj,['relative',actor.label,full[-1]],ids)
                elif frontier is not None and actor.label in person and actor.l==actor.r:
                    from frontier import resolve_mention
                    prior=[list(g) for _,g in groupby(words[:actor.l],key=lambda w:w.clause)]
                    options,chosen,receipts=resolve_mention(view,prior,words[actor.l])
                    for span in options:
                        if [w.form for w in span]!=person:continue
                        for loc,deps in match('location',subject=obj):
                            place=loc['value']
                            frontier.retain(words[place.l:place.r+1],'unresolved','location',
                                            (*deps,*ids,span[0].site),assumption=' '.join(person),
                                            operator=full[-1])
            return hits,True,False
        for source,slot,hole,phrases in (
                ('owner','subject','value',('owner of','person who owns')),
                ('custodian','subject','value',('holder of','person who holds')),
                ('give','item','to',('recipient of','person who received'))):
            head=next((x.split() for x in phrases if full[:len(x.split())]==x.split()),None)
            if not head:continue
            obj=identity(_name(full[len(head):]))
            witnesses=[(p,ids) for p,ids in match(source,**{slot:obj}) if hole in p]
            if len({p[hole].key for p,_ in witnesses})==1:
                for p,ids in witnesses:
                    destinations(p[hole].key,[source,p[hole].label,p[slot].label],ids)
            return hits,True,False
        qual=qualifier(target)
        if qual:
            for p,ids in possession(*qual):
                destinations(p['subject'].key,['owner',p['value'].label,p['subject'].label],ids)
            return hits,True,False
        if not move and q[1]!='did':
            obj=identity(_name(target))
            if obj in owner:
                if len(owner[obj])==1:
                    destinations(obj,['reference',_name(target)])
                return hits,True,False
    if goal:
        op,hole,args=goal
        filters={k:identity(_name(v)) for k,v in args.items()}
        qual=qualifier(args.get('item',[]))
        if qual:filters['item']=qual[1]
        for slots,ids in match(op,**filters):
            if hole not in slots:continue
            if qual:
                for p,deps in possession(*qual):
                    add(slots[hole],hole,'owner + '+op,[p['value'].label,p['subject'].label],ids,deps)
            elif len(ids)>1:
                add(slots[hole],hole,'reference + '+op,[m.label for k,m in slots.items() if k!=hole],ids)
        return hits,bool(qual),False
    return [],False,False
