"""English dependency adapter. Convert syntax into scoped, source-addressed arguments."""
from dataclasses import dataclass
from collections import Counter
from alignment import AUX,PRON,DET,NEG,denied,qwords,MODAL,PREP
from dependency5 import lemma
from grounded5 import label,usable,date,calendar_span
from semantic_math.completion import Port,Frame,Restriction

POSSIBLE={'if','unless','perhaps','possibly','could','might','would','may','should','maybe','allegedly','supposedly','apparently'}
CLAUSES={'ROOT','conj','advcl','relcl','xcomp','ccomp','acl','parataxis'}
def ancestors(c,i):
    seen=set()
    while 0<=i<len(c.w) and i not in seen:
        seen.add(i);yield i;i=c.head[i]

def head(c,i):
    return next((k for k in ancestors(c,i) if c.dep[k] in CLAUSES and c.tag[k].startswith('V')),None)

def cues(c):
    for i,t in enumerate(c.w):
        if t=='not' and c.w[i+1:i+2] in (['only'],['just'],['merely']):continue
        if t in NEG or t.endswith("n't") or t in ('no','cannot','without'):
            yield i,'denied'
        elif t in POSSIBLE:yield i,'hypothetical'

def restrictions(c):
    """Scope follows the governing predicate, with explicit inheritance on shared auxiliaries."""
    events={i for i,t in enumerate(c.tag) if t.startswith('V') and c.dep[i] in CLAUSES}
    for i,kind in cues(c):
        owner=head(c,i)
        if owner is None:
            yield Restriction(kind,None);continue
        affected={owner}
        for k in events:
            if owner not in ancestors(c,k):continue
            if c.dep[k] in ('xcomp','ccomp'):affected.add(k)
            if c.dep[k]=='conj' and c.child(k,'nsubj','nsubjpass') is None and not set(c.w[owner:k])&{'but','yet','however'}:
                affected.add(k)
        if c.w[i] in ('if','unless') and c.dep[owner]=='advcl':affected.add(c.head[owner])
        yield Restriction(kind,affected)
def qualifications(w):
    q=set()
    if denied(w) or 'without' in w:q.add('denied')
    if set(w)&(POSSIBLE|{'will','potential','possible','likely'}):q.add('hypothetical')
    return q
def review_scope(c,left,right,q):
    """Map the answer occurrence and the requested relation into the same local coordinate system."""
    ix=[i for i,m in enumerate(c.ms) if m.start()<right and m.end()>left]
    if not ix:return None
    terms={lemma(w) for w in q if w not in AUX|PRON|DET}
    verbs={j for j,t in enumerate(c.tag) if t.startswith('V') and lemma(c.w[j]) in terms and c.dep[j] in CLAUSES}
    heads=set(filter(lambda t:t is not None,(head(c,i) for i in ix)))
    target=verbs&heads or verbs or heads
    marks=list(restrictions(c))
    # A named participant of an embedded clause remains restricted if its governing verb is in focus.
    if len(verbs)>1 and not verbs&heads:target|=heads
    requests=qualifications(q)
    if any(x in c.w for x in ('if','unless')):
        # A marked condition must be preserved, including its direction and content.
        kind=next(t for t in ('if','unless') if t in c.w)
        skip=PREP|AUX|DET|PRON|POSSIBLE|{'how','much','what','many','when','where','why','which','who'}
        ix0=c.w.index(kind)
        end=next((i for i in range(ix0+1,len(c.w)) if c.w[i] in (',',';')),len(c.w))
        condition={lemma(t) for t in c.w[ix0+1:end] if t[0].isalnum() and t not in skip}
        ask={lemma(t) for t in q if t not in skip}
        if kind not in q or not condition or len(condition&ask)*2<len(condition) or denied(c.w[ix0:end])!=denied(q):
            requests.discard('hypothetical')
    return target,marks,requests,ix

def reading_features(c,ix,q):
    from neuro_infer import content
    terms=set(content(' '.join(q)))
    outside={lemma(t) for i,t in enumerate(c.w) if i not in ix and t[0].isalnum()}
    answer_tags={c.dep[i] for i in ix}
    nominal=bool(answer_tags&{'nsubj','nsubjpass','dobj','pobj','attr','appos','compound','nummod','oprd','amod','npadvmod','poss','acomp','advmod'})
    return len(terms&outside),nominal

def reporting(c):
    return bool(set(c.w)&{'said','says','claimed','claims','believes','believed','planned','wanted','denied','reported','reportedly','intended','suggested'} or
        c.raw.lstrip().startswith(('"','“')) or '”' in c.raw)

@dataclass
class Decoded:
    frame:Frame
    ports:list
    surface:dict
    tokens:dict
    head:int
    inherited:list
    restrictions:list

def events(c,pred):
    w=c.w
    if any(k in c.raw for k in ('"','“','”','?')) or set(w)&{'nor','either','or','neither','instead','alleged','reportedly','claimed','supposed','probably','wanted','planned','asked','intended','said','tried','believed'}:return
    for j,dep in enumerate(c.dep):
        if dep not in ('ROOT','conj','relcl','advcl') or not c.tag[j].startswith('V') or lemma(w[j])!=pred:continue
        if dep=='advcl' and not any(w[i] in ('when','after','before','while') for i in c.children[j]):continue
        a=c.child(j,'nsubj','nsubjpass');o=c.child(j,'dobj','obj')
        parent=c.head[j];implicit=set()
        if dep=='conj' and a is None and parent<len(w) and c.dep[parent]=='ROOT':
            a=c.child(parent,'nsubj','nsubjpass')
            if a is not None:implicit.add(a)
        if a is None:continue
        passive=c.dep[a]=='nsubjpass' or c.child(j,'auxpass') is not None
        if dep=='relcl' and parent<len(w) and c.tag[parent].startswith('NN'):
            if w[a] in ('who','which','that'):a=parent;implicit.add(a)
            if o is not None and w[o] in ('which','that','whom'):o=parent;implicit.add(o)
        if passive:a,o=c.prep(j,'by'),a
        if any(i is not None and c.child(i,'conj','cc') is not None for i in (a,o)):continue
        fixed={'role:predicate':pred};ports=[];spans={};tokens={};holes={};inherited=[]
        def add(field,i,raw=None):
            if i is None:return
            raw=raw or c.chunk(i,field=='patient')
            value=label(raw)
            if not usable(value) or field in tokens:return
            role='role:'+field
            spans[value]=raw;tokens[field]=i
            addr=(c.site,i)
            if i in implicit:inherited.append(field)
            holes[role]=addr;ports.append(Port(addr,value,c.site))
        add('actor',a);add('patient',o)
        for i in c.children[j]:
            prep=w[i]
            k=c.child(i,'pobj')
            if k is None or prep not in ('in','at','during','to','near','from','on','with'):continue
            if c.child(k,'conj','cc','relcl') is not None:continue
            if date(w[k]) and prep in ('in','during','on'):
                add('time',k,calendar_span(c,k))
                if w[k].isdigit() and len(w[k])==4:
                    fixed['role:year']=w[k];spans[w[k]]=w[k]
            elif prep!='during':add({'with':'partner','from':'origin'}.get(prep,'place'),k)
        if o is not None and c.child(o,'nummod') is not None:
            num=c.child(o,'nummod')
            if w[num].isdigit() and not date(w[num]) and not set(w)&{'more','less','than','about','nearly','over','under','almost'}:
                add('count',num,w[num]);fixed['role:unit']=lemma(w[o])
        yield Decoded(Frame(c.site,'op:event',tuple(fixed.items()),tuple(holes.items())),ports,spans,tokens,j,inherited,list(restrictions(c)))

def decode_request(chart,w,req):
    import grounded5 as g
    if not w or w[0] not in ('what','who','which','when','where','how','in','on','whom') or denied(w) or set(w)&(MODAL|{'or','except'}):return
    if req and req[0]!='event':return
    if not req:
        # Restrict initial expansion to predicates actually governing a decoded fragment.
        possible={lemma(t) for t in w[1:] if t not in AUX}
        if not possible:return
        old=chart.events
        try:
            chart.events=old|{lemma(c.w[j]) for c in chart.clauses.values() for j,dep in enumerate(c.dep)
              if dep in ('ROOT','relcl','advcl','conj') and c.tag[j].startswith('V') and lemma(c.w[j]) in possible}
            req=g.request(w,chart)
        finally:chart.events=old
    return req

def question_form(text,w):
    return text.rstrip().endswith('?') or bool(set(w)&{'name','list','identify','describe'})

def event_addresses(c,question,answer,offset):
    """Return occurrence identities, never matching two events by shared answer text."""
    keys={lemma(t) for t in question if t not in AUX|PRON|DET}
    requested={i for i,t in enumerate(c.tag) if t.startswith('V') and c.dep[i] in CLAUSES and lemma(c.w[i]) in keys}
    addressed=set()
    if answer.get('site')==c.site and isinstance(answer.get('start'),int) and isinstance(answer.get('end'),int):
        for i,m in enumerate(c.ms):
            if offset+m.start()<answer['end'] and offset+m.end()>answer['start']:
                owner=head(c,i)
                if owner is not None:addressed.add(owner)
    return requested,addressed
