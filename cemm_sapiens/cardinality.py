"""Cardinality constraints. Count occurrences separately from their patients."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Measure:
    uid:str
    unit:str
    value:int
    tick:int
    whole:bool

def domain(part,observed):
    """Only accept an unambiguous earlier extent of the same collection.
    A second subdivision needs explicit bookkeeping of its own."""
    if part.whole or not part.unit or not isinstance(part.value,(float,int)):return
    prior=[x for x in observed if x.unit==part.unit and x.tick<part.tick]
    if len(prior)!=1:return
    total=prior[0]
    if total.whole and isinstance(total.value,(float,int)) and 0<=part.value<=total.value:
        return total.uid

def extent_terms(event,source,unit):
    return (('compute','equal','?event',event,True),
            ('role',source,'item',unit),('role',source,'amount','?extent'),
            ('scalar','?extent','?total'),('role','?event','amount','?portion'),
            ('scalar','?portion','?number'),('compute','equal','?number','?total',True))

def stock_request(tags,ledger=False):
    """A locative action may imply possession without querying a balance."""
    return bool(ledger or 'own_state' in tags or
        (tags & {'own','possession'} and not tags & {'motion','move_item','locate'}))

def confirmed_delta(sign,phase,tense,context,latent):
    return (sign>0 and not context and not latent and tense!='future' and
            phase in ('actual','completed','result'))

def outgoing(tags,participant,unit,recipient):
    return (bool(participant and unit) and participant!=recipient and
            {'pass','transfer'}<=tags and not tags & {'receive','acquire'})

def known_stock(rows,subject):
    if len(rows)!=1:return
    current,_=rows[0]
    if current.subject==subject and current.exact:return current

def frequency(events,lookup,scalars):
    """Only add an increment to an explicitly witnessed earlier base.
    When counting absolute events, each unqualified occurrence counts once.
    """
    sequence=[]
    for eid in set(events):
        event=lookup.get(eid)
        if not event:return
        port=event.roles.get('frequency')
        n=scalars.get(port) if port is not None else 1
        if type(n) not in (float,int) or n<1 or int(n)!=n:return
        if 'frequency_modifier' in event.roles and port is None:return
        sequence.append((getattr(event,'start',0),'frequency_modifier' in event.roles,int(n)))
    base=min((t for t,relative,n in sequence if not relative),default=None)
    if base is None or any(relative and t<=base for t,relative,n in sequence):return
    return sum(n for t,relative,n in sequence)

def single_extent(uid,op,owner,item,unit):
    """A definite singular patient with a unit stock at the event boundary.
    A ledger alone cannot license either the operation or its participant."""
    return (('event','?event',op),('compute','equal','?event',uid,True),
            ('role','?event','actor',owner),('role','?event','item',item),
            ('stamp','?event','?boundary'),
            ('quantity_window',owner,unit,'?answer',unit,'?from','?until'),
            ('compute','le','?from','?boundary',True),
            ('compute','greater','?until','?boundary',True),
            ('compute','equal','?answer',1,True))

def repetition(lang,words,data):
    """Locate frequency and its direction in the governing predicate's span."""
    from .reconstruction import Anchor
    if data.get('_alignment'):
        anchors,units,h=data['_alignment']
    else:
        hs=[j for j,w in enumerate(words) if lang.lemma(w.form)==data.get('op')]
        if len(hs)!=1:return
        anchors,units,h=(),tuple(w.form for w in words),hs[0]
    if h is None or h<0:return
    lex=lang.scene.lex.data
    counts=lex.get('frequency',{})
    units_of_count=lex.get('frequency_units',())
    changes=lex.get('frequency_changes',{})
    matches=[]
    for i in range(h+1,len(words)):
        w=words[i]
        # A coordinating connector alone may join two adverbials. Only
        # stop at an actual clause boundary or another governing action.
        if w.has('comma','conditional','context_link') or (
                w.has('clause_link') and not w.has('conj')):break
        if w.known and w.has('form:completed','form:ongoing') and not w.has('aux'):break
        if i>h+1 and words[i-1].has('goal_link','conj') and w.known and not w.has('direction'):break
        if w.form in counts:
            matches.append((i,i+1,counts[w.form],None))
        elif w.form in units_of_count and i>h+1:
            modifier=i-1 if words[i-1].form in changes else None
            start=i-2 if modifier is not None and i>h+2 else i-1
            if not words[start].has('number','quantity','quantifier') and not words[start].form.isdigit():continue
            value=lang.scalar(words[start].form)
            if modifier is not None and changes[words[modifier].form]!='add':value=None
            matches.append((start,i+1,value,modifier))
    if not matches:return
    start,end,value,modifier=matches[0]
    if len(matches)>1:value=None
    if any(a.start<end and a.end>start and a.path not in ('item','amount','time') for a in anchors):return
    f=Anchor.at('frequency',units,start,end)
    for p in ('item','amount','time'):
        text=data.get(p)
        if text and text in (*units[start:end],f.surface) and (
                text==f.surface or text not in units[:start]):data.pop(p)
    data['frequency']=f.surface
    data['_frequency_value']=value
    extra=[f]
    if modifier is not None:
        data['frequency_modifier']=units[modifier]
        extra.append(Anchor.at('frequency_modifier',units,modifier,modifier+1))
    data['_alignment']=(tuple(a for a in anchors if a.end<=start or a.start>=end)+tuple(extra),units,h)

def single_patients(view,op,subjects,unit):
    """A singular patient must be named in this event, not inferred from
    an unrelated stock entry. Refuse repeated or ambiguous observations."""
    from .situation import key,singular
    for owner,prefix in subjects:
        candidates=[]
        for c in view.claims:
            if c.op!=op or not confirmed_delta(c.sign,c.phase,c.tense,c.context,c.interpretation):continue
            ports=dict(c.roles)
            item=ports.get('item')
            if item and ports.get('actor')==owner and singular(key(view.display(item)))==unit:
                candidates.append((c,ports,item))
        if len(candidates)!=1:continue
        c,ports,item=candidates[0]
        if 'amount' in ports or key(view.display(item))!=unit or item in view.k.collections:continue
        if c.uid not in view.alignments:continue
        anchors,words,_=view.alignments[c.uid]
        if any(a.path=='item' and a.start>0 and view.language.has(words[a.start-1],'definite') for a in anchors):
            yield (*prefix,*single_extent(c.uid,op,owner,item,unit))

def measured_roles(tags,roles,patient):
    """A fronted measured patient occupies a direct-object port.
    In a dative frame a remaining object must bind the recipient."""
    fields={k:str(v) for k,v in roles.items() if k not in ('relation','amount','item','actor')}
    rest=roles.get('item')
    if patient and rest and patient!=rest and tags & {'pass','give'}:
        if 'to' in fields and fields['to']!=rest:return
        fields['to']=rest
    return fields

def transfer_readings(lexicon,ops,operator,roles):
    """Enumerate declared inverse senses only. A shared feature cannot
    turn a gift into a sale or award."""
    for lens in lexicon.get('converses',()):
        if operator not in lens['to']:continue
        subject,value,origin=lens['direct']
        left,right=lens['inverse']
        mapping={left:subject,right:value,'origin':origin}
        ports={mapping.get(k,k):v for k,v in roles.items()}
        if len(ports)!=len(roles):continue
        for predicate in lens['from']:
            if predicate in ops:yield predicate,ports

def complements(units):
    """Rebuild right arguments after the measure and predicate exchange
    their proposed positions. All remaining content needs an address.
    Input consists of (surface, dependency, discard, embedded) records.
    """
    fields={};port='item';buffer=[]
    for surface,edge,discard,embedded in units:
        if embedded:return
        if discard:continue
        if not edge:
            buffer.append(surface)
            continue
        if buffer:
            fields[port]=' '.join(buffer)
            buffer=[]
        elif port!='item':return
        port='to' if edge=='target' else edge
        if port in fields:return
    if buffer:fields[port]=' '.join(buffer)
    elif port!='item':return
    return fields
