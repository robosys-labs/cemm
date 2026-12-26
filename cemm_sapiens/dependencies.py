"""Bind directional modifiers and nominal dependencies to their own governors."""
from collections import defaultdict
from .incidence import unique_head,project,bearer,ordered
from .reconstruction import Anchor
from .joint import Obligation

def prefix(words):
    if not words or not words[0].has('prep:before','prep:after','prep:location','prep:time'):return
    comma=next((i for i,w in enumerate(words) if w.has('comma')),None)
    stop=comma or next((i for i,w in enumerate(words) if i>1 and w.has('subject_ref')),None)
    if not stop or stop<2 or stop>=len(words)-1:return
    if any(w.has('form:completed','aux','modal','conditional','cop','quote','relative')
           for w in words[1:stop]):return
    return stop,stop+int(comma is not None)

def principal(lang,words):
    """Require unambiguous finite morphology, not just a lexical verb sense."""
    indexes=[i for i,w in enumerate(words) if i and w.known and w.has('form:completed')
             and not w.has('aux','modal','cop')]
    excluded=[i for i in indexes if words[i-1].has('drop','attribute','number','possessive')]
    clear=not any(w.has('neg','negative','relative','quote','conditional','cop','modal',
                         'communication','conj','attitude','aux') for w in words)
    return unique_head(indexes,excluded,clear)

def recover(lang,words,rows):
    """A unique finite head between closed nominals licenses a complete reading.
    Never replace another licensed predicate or discard a dependent clause."""
    from .acquired import FormProposal
    cut=prefix(words)
    start=cut[1] if cut else 0
    local=words[start:]
    if len(local)<4:return rows
    h=principal(lang,local)
    if h!=1 or not local[h+1].has('definite','indefinite'):return rows
    if not (local[0].proper or local[0].has('person','subject_ref','animate')):return rows
    if any(w.known and w.has('form:completed') or w.role() or w.has('comma','clause_link','possessive')
           for w in local[h+1:]):return rows
    if any(not w.has('color','attribute') for w in local[h+2:-1]):return rows
    if local[-1].has('drop','subject_ref','poss_ref','object_ref','interrogative'):return rows
    op=lang.lemma(local[h].form)
    if any(c['op']==op or c['op']=='state' or c.get('context') or c.get('phase') for r in rows for c in r.claims):return rows
    if any(w.has('clause_link') and i!=0 for i,w in enumerate(words)):return rows
    data={'op':op,'actor':local[0].form,'item':local[-1].form}
    if local[0].proper:data['_proper_roles']='actor'
    data['_fresh_roles' if local[h+1].has('indefinite') else '_definite_roles']='item'
    for w in local[h+2:-1]:
        port='shade' if w.has('color') else 'item_attribute'
        if port in data:return rows
        data[port]=w.form
        if port=='shade':data['_shade_role']='item'
    return (FormProposal((data,),(lang.base_source,),1.),)

def enrich(view,words,data):
    lang=view.language
    if data.get('speaker') or data.get('condition') or data['op']=='state':return
    units=tuple(w.form for w in words)
    heads=[i for i,f in enumerate(units) if lang.lemma(f)==data['op']]
    if len(heads)!=1:return
    h=heads[0]
    if not h:return
    anchors=list(data.get('_alignment',((),))[0])
    def add(path,start,stop):
        witness=Anchor.at(path,units,start,stop)
        old=data.get(path)
        if old and old!=witness.surface:return
        data[path]=witness.surface
        if not any(a.path==path for a in anchors):anchors.append(witness)
    cut=prefix(words)
    if cut and h>cut[1] and not any(w.has('form:completed','cop') for w in words[cut[1]:h]):
        stop,start=cut
        if h==start+1 and words[start].has('subject_ref') and not data.get('actor'):
            data['actor']=units[start]
        if words[0].has('prep:before','prep:after'):
            phrase=' '.join(units[1:stop])
            if not data.get('time') or data['time']==phrase:
                add('time',1,stop)
                add('time/direction',0,1)
        elif words[0].has('prep:location') and not any(w.has('time','time_hint') for w in words[1:stop]):
            j=1
            while j<stop and words[j].has('drop'):j+=1
            if j<stop and (not data.get('location') or any(w.has('prep:location') for w in words[h+1:])):
                add('setting',j,stop)
                add('setting/relation',0,1)
    # Resolve the immediate head of an of-phrase by source adjacency.
    # A quantity makes the measured substance accessible as an argument.
    # A container instead contributes a relation between two distinct objects.
    for j,w in enumerate(words):
        if not j or not w.has('prep:possessor') or j+1>=len(words):continue
        hosts=[role for role in ('actor','item','location','to','origin')
               if data.get(role)==units[j-1]]
        if len(hosts)!=1:continue
        parent=hosts[0]
        terms=lang.scene.lex.data.get('nominal_quantities',())
        kind=('extent' if lang.lexicon.variants(units[j-1]).intersection(terms) else
              'content' if words[j-1].has('container') else '')
        if not kind:continue
        stop=next((i for i in range(j+1,len(words)) if words[i].role() or
                  words[i].has('conj','comma','clause_link','relative','form:completed',
                               'cop','aux','modal')),len(words))
        if stop!=j+2 or words[j+1].has('person_ref','object_ref','plural_ref','person','number','drop'):continue
        old=parent+'/possessor' if parent+'/possessor' in data else 'descriptor_possessor' if parent=='actor' else 'possessor'
        if data.get(old)!=units[j+1]:continue
        data.pop(old)
        anchors=[a for a in anchors if a.path!=old]
        add(parent,j-1,j)
        add(parent+'/'+kind,j+1,stop)
        add(parent+'/link',j,j+1)
    if anchors:data['_alignment']=(tuple(anchors),units,h)

def consequences(view,c,roles):
    if c.context or c.sign<0 or c.tense=='future' or c.interpretation or c.phase not in ('actual','completed','result'):return
    if not view.language:return
    # Nominal ownership is a persistent relation of the described entity,
    # not a role that must be repeated by every later event involving it.
    # Keeping it as an ordinary state lets statements and questions share the
    # same reconstruction (``her brother ... he ate`` / ``her brother eat?``).
    for path,owner in roles.items():
        if not path.endswith('/owner'):continue
        subject=roles.get(path[:-6])
        if subject:view._write('owner',subject,owner,c,persistent=True)
    inside=view.language.scene.lex.data.get('content_qualifier')
    for path,ident in roles.items():
        if not path.endswith('/content'):continue
        host,_,rel=path.rpartition('/')
        edge=bearer(roles.get(host),rel,ident,{'content'})
        if edge and inside:
            view._write('location',*edge,c,qualifier=inside)
    if roles.get('setting') and roles.get('actor') and not view._has(c.op,'travel'):
        # Fronted place is a setting at occurrence time. Never make it
        # persist as a location after this occurrence.
        actor=roles['actor']
        if not view.state('location',actor,c.time):
            view._write('location',actor,roles['setting'],c,qualifier=roles.get('setting/relation'),bounded=True)
    if (roles.get('location') and roles.get('actor') and c.op!='state' and
            not view._has(c.op,'motion','travel','move_item','locate')):
        # An event-local locative is still a real co-location even when the
        # verb is not a lexical state (crouch beside, work in, eat at).  Bound
        # it to the occurrence so it can establish an initial/history value
        # without incorrectly persisting through later motion.
        actor=roles['actor']
        if not view.state('location',actor,c.time):
            view._write('location',actor,roles['location'],c,
                        qualifier=roles.get('relation'),bounded=True)

def chronology(view):
    """Use explicit ordering of two adjacent clauses within one report.
    This never mutates the journal clock or combines alternative parses."""
    from .grounding import tokenize
    grouped=defaultdict(list)
    for c in view.claims:
        if c.context or c.interpretation or c.sign<0 or c.op=='state' or c.phase not in ('actual','completed'):continue
        grouped[c.uid.partition('.')[0]].append(c)
    ranks={}
    if view.language:
        for rid,pair in grouped.items():
            if len(pair)!=2 or rid not in view._text:continue
            ws=tokenize(view.language,view._text[rid])
            idx=[i for i,w in enumerate(ws) if w.has('prep:before','prep:after')]
            if len(idx)!=1:continue
            i=idx[0]
            if any(w.has('conditional','quote','modal') for w in ws):continue
            op=[view._lemma(w.form) for w in ws]
            if pair[0].op not in op[:i] or pair[1].op not in op[i+1:]:continue
            first,last=pair if ws[i].has('prep:before') else reversed(pair)
            ranks[first.uid]=0
            ranks[last.uid]=1
    return ranks

def qualify(view,event,target,value):
    if not event or not target:return value
    if target=='time':
        words=ordered(view.display(event.roles.get('time/direction')),value)
        return ' '.join(map(str,words)) if words else value
    dependent=event.roles.get(target+'/extent') or event.roles.get(target+'/content')
    if dependent and event.roles.get(target+'/link'):
        return ' '.join(map(str,(value,view.display(event.roles[target+'/link']),view.display(dependent))))
    return value

def measured(lang,words,rows):
    """Require a shared, explicitly measured NP to keep its governor.
    Eliminate only the reading which reverses the unit into a predicate
    and recasts the cardinal as its subject."""
    if len(rows)<2 or any(w.has('clause_link','conj','relative','quote') for w in words):return rows
    conflicts=set()
    for r in rows:
        if len(r.claims)!=1:continue
        claim=r.claims[0]
        for i in range(1,len(words)-2):
            v,n,u=words[i:i+3]
            if (v.known or v.inflected) and claim.get('actor')==words[i-1].form and (
                    claim['op']==lang.lemma(v.form) and lang.scalar(n.form) is not None
                    and claim.get('amount')==n.form and claim.get('item')==u.form):
                conflicts.add((lang.lemma(u.form),n.form))
    keep=[r for r in rows if not (len(r.claims)==1 and
           (r.claims[0]['op'],r.claims[0].get('actor')) in conflicts)]
    return tuple(keep or rows)

def inverse(view,words,row):
    """Read the requested hole against live frames before a right argument
    can be consumed as a transitive verb particle. Keep each restriction
    on the same occurrence. Never infer a role solely by lexical overlap."""
    lang=view.language
    if row.requested not in ('object','person','time'):return
    f=dict(row.roles)
    if set(f)-{'actor','item','relation','location','to','origin','item_attribute'}:return
    if any(w.has('form:ongoing','relative','neg','negative','modal','cop','ordinal',
                 'quantifier','clause_link','context_link') for w in words[1:]):return
    if not words[0].has('interrogative'):return
    op=lang.lemma(row.operator)
    if not op and row.requested in ('object','person') and len(words)>2:
        if words[1].known and words[1].has('form:completed') and f.get('item_attribute')==words[1].form:
            op=lang.lemma(f.pop('item_attribute'))
    if 'item_attribute' in f:return
    positions=[i for i,w in enumerate(words) if i and not w.has('aux','cop') and
               lang.lemma(w.form)==op and not words[i-1].has('drop')]
    if len(positions)!=1:return
    h=positions[0]
    if row.requested=='time' and f.get('actor'):hole='time'
    elif row.requested=='object' and f.get('actor') and not f.get('item'):hole='item'
    elif h==1 and not f.get('actor') and f.get('item'):hole='actor'
    else:return
    if not f or any(lang.has(v,'subject_ref','object_ref','person_ref','plural_ref') for v in f.values()):return
    if any(w.has('number','poss_ref','comparison_link') for w in words[1:]):return
    # Require the entire explicit nominal/marker sequence. Omitted qualifiers
    # must never be used as permission to relax the event query.
    surface=[w.form for i,w in enumerate(words) if i and i!=h and not w.has('drop','aux')]
    from collections import Counter
    if Counter(' '.join(surface).split())!=Counter(' '.join(f.values()).split()):return
    if 'relation' in f and not {'location','origin','to'}&f.keys():return
    domains={port:tuple(view.resolve(name,True)) for port,name in f.items()}
    for c in view.claims:
        if c.op!=op or c.context or c.interpretation or c.tense=='future' or c.sign<0:continue
        if c.phase not in ('actual','completed','result') or c.uid in view.unsettled:continue
        ports=dict(c.roles)
        # Reserve simple learned paths for the ordinary compiler. A constrained
        # marker, a changed head, or a nested nominal requires joint inversion.
        if not ('relation' in f or row.operator!=op or any('/extent' in k for k in ports)):continue
        r=project(ports,domains,hole)
        if not r:continue
        # The question binds a variable across roles. A witness licenses
        # the path, never its own identity or an unasked restriction.
        # Opposite evidence and competing answers must still be joined.
        yield Obligation(op,hole,r.fixed,row.source)
