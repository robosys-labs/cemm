"""Local projections into Session. Preserve the whole descriptive port and its owner."""
from calendar import month_name, monthrange
from dataclasses import dataclass
from itertools import groupby
import re
from alignment import BE, AUX, NEG, MODAL, PREP, JOIN, PRON, key, marked, denied
from composition import Port, _PRONOUN, _surface

MONTH={m.lower():i for i,m in enumerate(month_name) if i}
CONTEXT=MODAL|{'whether','perhaps','possibly','apparently','reportedly','allegedly','either','or',
               'believed','believes','rumored','claimed','claims','supposed','according','unless','seems'}
BOUNDARY=PREP|JOIN|{'or','which','that','who','whose','where','when','whom','while','than','whether'}
INVALID={'up','down','away','out','then','later','now','once','first','also','however','finally','today'}
RESTRICTED={'former','future','possible','alleged','potential','would-be','fake','imitation',
            'imaginary','fictional','aspiring','supposed','pretend','prospective','ex'}
def restricted(p):
    return bool(set(p.label.split())&RESTRICTED)
def scoped(row):
    return any((w.form in CONTEXT and not (w.raw=='May' and i+1<len(row) and row[i+1].raw.isdigit()))
               or w.form.endswith("n't") or w.form in {'never','nor','neither','no'}
               or any(c in w.gap for c in '"“”‘’\'') for i,w in enumerate(row))

def surface(s,p):
    w=s.charts[s.owner[p.site]]
    e=s.view.rows[p.site]
    start=e['meta']['start']
    return e['raw'][w[p.l].start-start:w[p.r].end-start]

def port(s,row,kind='name'):
    if not row:return
    if kind=='name':
        if row[0].form=='the':row=row[1:]
        if not row or len(row)>12 or row[0].form in _PRONOUN|INVALID|PRON|AUX|PREP|NEG|CONTEXT:return
        if not row[0].raw[0].isupper() and not row[0].raw[0].isdigit():return
        for w in row:
            if w.raw[0].islower() and w.form not in ('of','the','and','de','del','van','von','da','di','in','la','du','for','a'):return
            if w.form.endswith("'s") or w.form in NEG:return
        if row[-1].raw[0].islower() or any(';' in w.gap for w in row[1:]):return
    label=' '.join(w.form for w in row)
    identity=s.identity(label) if kind=='name' else (kind,label)
    if identity:return Port(identity,label,row[0].i,row[-1].i,row[0].site)

def bounds(label):
    """Closed calendar interval, never substitute January for a missing month."""
    fields=label.split()
    if not re.fullmatch('[1-9][0-9]{2,3}',fields[-1]):return
    y=int(fields[-1])
    if len(fields)==1:return (y,1,1),(y,12,31)
    m=next((MONTH[t] for t in fields[:-1] if t in MONTH),None)
    if not m:return
    last=monthrange(y,m)[1]
    if len(fields)==2:return (y,m,1),(y,m,last)
    day=next((int(t) for t in fields[:-1] if re.fullmatch('[0-9]{1,2}',t)),0)
    if 1<=day<=last:return (y,m,day),(y,m,day)

def calendar_ports(s,row):
    start=0
    for i,w in enumerate(row):
        if not re.fullmatch('[1-9][0-9]{2,3}',w.form):continue
        a=i
        while a>start and i-a<2 and (row[a-1].form in MONTH or re.fullmatch('[0-9]{1,2}',row[a-1].form)):a-=1
        p=port(s,row[a:i+1],'calendar')
        if p and bounds(p.label):yield p
        start=i+1

def leading(row,nominal=False):
    for j,w in enumerate(row):
        if (w.form in BOUNDARY|BE or (j and any(c in w.gap for c in ',;('))
            or (nominal and j and marked(w.form) and w.raw.islower())
            or (not nominal and w.raw[0].islower() and w.form not in ('de','van','von','la','of','the','del','di'))):
            return row[:j]
    return row

def project(s,owner,row):
    """Read positive prefixes locally. Past a scope boundary no new direct edge is licensed."""
    raw=s.view.rows[row[0].site]['raw']
    if raw.lstrip().startswith(("'",'“','"','‘')):return
    site=row[0].site
    def add(op,x,y,neg=False):
        if x and y and x.key!=y.key:s.add(owner,op,x,y,(site,),neg)
    # Parentheses are an owned operand. Their contents cannot change the matrix subject.
    opening=next((i for i,w in enumerate(row) if '(' in w.gap),len(row))
    closing=next((i for i in range(opening+1,len(row)) if ')' in row[i].gap),len(row))
    if opening<len(row) and not scoped(row[:opening]):
        subject=port(s,row[:opening])
        inside=row[opening:closing]
        if subject and not scoped(inside) and not denied(w.form for w in inside):
            dates=list(calendar_ports(s,inside))
            if len(dates)==1 and 'born' in [w.form for w in inside]:
                add(('date','birth'),subject,dates[0])
            if len(dates)==2 and re.search(r'[\u2013\u2014-]',s.charts[s.owner[site]][dates[1].l].gap):
                # A bare range on a title need not be a person's lifetime.
                if ('born' in {t.form for t in inside} or
                    (len(subject.label.split())>=2 and any(t.form in MONTH for t in inside))):
                    add(('date','birth'),subject,dates[0])
                    add(('date','death'),subject,dates[1])
        if closing<len(row) and row[closing].form in BE:row=row[:opening]+row[closing:]
    v=next((i for i,w in enumerate(row) if i and w.raw[0].islower() and
            (w.form in AUX or marked(w.form))),None)
    if not v or ',' in row[v].gap or scoped(row[:v+1]):return
    # A definite common noun can be a discourse topic without a named
    # individual. Its modifiers and the parenthetical remain source owned.
    if row[v].form in BE and v>1 and row[0].form=='the' and row[1].raw.islower():
        topic=row[1:v]
        start=v+1
        neg=start<len(row) and row[start].form=='not'
        start+=int(neg)
        if start<len(row) and row[start].form in ('a','an','the'):
            start+=1
            stop=next((i for i in range(start,len(row)) if row[i].form in BOUNDARY|AUX|{'of'} or
                       ';' in row[i].gap),len(row))
            block=row[start:stop]
            if (block and not scoped(block) and not denied(w.form for w in block)
                and (stop==len(row) or row[stop].form!='or') and not any(w.form in NEG|BOUNDARY for w in topic)):
                add(('restriction','nominal'),port(s,topic,'topic'),port(s,block,'nominal'),neg)
    x=port(s,row[:v])
    if not x:return
    cop=row[v].form in BE
    j=v+int(row[v].form in AUX)
    neg=j<len(row) and row[j].form=='not'
    j+=int(neg)
    if j>=len(row) or scoped(row[:j+1]):return
    def location(j,negative=False):
        if j>=len(row):return
        if row[j].form=='located':j+=1
        if j>=len(row) or row[j].form!='in':return
        span=leading(row[j+1:])
        if not span or scoped(row[j:j+len(span)+1]) or span[0].raw[0].isdigit():return
        if len(row)>j+len(span)+1 and row[j+len(span)+1].form=='or':return
        add(('place','in'),x,port(s,span),negative)
    if cop:location(j,neg)
    if cop and row[j].form in ('a','an'):
        body=leading(row[j+1:],True)
        if not body or scoped(body) or denied(w.form for w in body):return
        # Adverbs modifying an attached participle are outside the matrix head.
        if j+1+len(body)<len(row) and marked(row[j+1+len(body)].form):
            while len(body)>1 and (body[-1].form.endswith('ly') or body[-1].form in ('best','well','first')):
                body=body[:-1]
        if not body[-1].raw.islower() or body[-1].form in AUX|PRON|INVALID:return
        stop=j+1+len(body)
        if stop<len(row) and row[stop].form=='or':return
        add(('kind','description'),x,port(s,body,'nominal'),neg)
        if neg:return
        j=stop
        location(j)
        # A relative predicate restricts the original subject. Keep its
        # marker and address separate from asserted training events.
        if j<len(row) and row[j].form in ('who','that','which'):
            marker=next((k for k in range(j+2,len(row)) if row[k].form in PREP),None)
            if marker and marker+1<len(row):
                phrase=row[j+1:marker+1]
                obj=leading(row[marker+1:])
                if (obj and not scoped(phrase+obj) and not denied(t.form for t in phrase)
                    and not any(t.form in JOIN|BE for t in phrase)
                    and not any(t.form=='or' for t in row[marker+1:])):
                    add(('dependent',' '.join(t.form for t in phrase)),x,port(s,obj))
        if j<len(row) and row[j].form in ('that','which','who') and j+1<len(row) and row[j+1].form in BE:
            j+=2
        elif j<len(row) and (row[j].form=='and' or ',' in row[j].gap):
            # Parallel descriptors share the subject, never a new witness.
            while j<len(row):
                if row[j].form=='and':j+=1
                if j<len(row) and row[j].form in ('a','an'):j+=1
                part=leading(row[j:],True)
                if (not part or len(part)>5 or scoped(part) or denied(w.form for w in part)
                    or any(not w.raw.islower() or w.form in AUX|PRON|BOUNDARY or marked(w.form)
                           for w in part)):break
                j+=len(part)
                if j<len(row) and row[j].form=='or':break
                add(('kind','description'),x,port(s,part,'nominal'))
                if j==len(row) or (row[j].form!='and' and ',' not in row[j].gap):break
            return
        if j>=len(row):return
    if scoped(row[j:j+1]):return
    verb=row[j].form
    if verb in CONTEXT|NEG|BOUNDARY or (not marked(verb) and not neg and verb!='born'):return
    op={'born':'birth','died':'death'}.get(verb,key(verb))
    tail=row[j+1:]
    if not tail:return
    if op in ('birth','death') and tail[0].form=='in':
        span=leading(tail[1:])
        if (span and span[0].form not in MONTH and not span[0].raw[0].isdigit()
            and not scoped(tail[:len(span)+1]) and not any(t.form=='or' for t in tail)):
            add(('place',op),x,port(s,span),neg)
    if tail[0].form in ('in','on'):datepart=tail[1:]
    else:datepart=tail
    if datepart and (datepart[0].form in MONTH or datepart[0].form.isdigit()):
        p=next(calendar_ports(s,datepart[:3]),None)
        if p and p.l==datepart[0].i and not scoped(datepart[:p.r-p.l+1]):
            add(('date',op),x,p,neg)
    passive=cop and tail[0].form=='by'
    if cop and not passive:return
    if passive:tail=tail[1:]
    elif tail[0].form in PREP:
        # Keep the marked argument distinct from a direct object.
        op+=' '+tail[0].form
        tail=tail[1:]
    elif not neg:
        layout=_surface([w.form for w in row],s.lex,set())
        if layout and layout[0].startswith('event ') and layout[1]['actor']==(0,v):
            op=layout[0][6:]
            tail=row[layout[1]['item'][0]:]
    if not tail or ',' in tail[0].gap:return
    if not passive and tail[0].form in ('a','an'):
        desc=leading(tail[1:],True)
        if (desc and desc[-1].raw.islower() and not scoped(desc) and not denied(t.form for t in desc)
            and not (len(tail)>len(desc)+1 and tail[len(desc)+1].form=='or')):
            # Existential item only. Never merge two occurrences by nominal spelling.
            p=port(s,desc,'nominal')
            local=Port(('occurrence',site,p.l,p.r),p.label,p.l,p.r,site)
            add(('event',op),x,local,neg)
            if not neg:add(('kind','description'),local,p)
        return
    span=leading(tail)
    if not span or scoped(span):return
    if len(span)<len(tail) and tail[len(span)].form=='or':return
    y=port(s,span)
    if passive:add(('event',op),y,x,neg)
    else:add(('event',op),x,y,neg)

@dataclass(frozen=True)
class Example:
    operation:str
    slot:int
    participant:Port
    other:Port
    description:Port
    sites:tuple
    @property
    def head(self):return self.description.label.split()[-1]

def examples(s,source):
    """Join only observed edges. Predicted ports never enter Session.index."""
    from nucleus.validation import unify
    edges=s.index[source]
    for rel,x,y,ids in edges:
        if rel[0]!='event':continue
        for slot,(subject,other) in enumerate(((x,y),(y,x))):
            for env,more in unify(edges,[(('kind','description'),subject.key,0)]):
                if not s.spend():return
                if not restricted(env[0]):
                    yield Example(rel[1],slot,subject,other,env[0],tuple(dict.fromkeys(ids+more)))

def nominal_examples(s,source):
    """One immediate modifier context per overt head. Retain the full phrase."""
    for r,x,y,ids in s.index[source]:
        if r[0]!='kind' or restricted(y):continue
        tokens=y.label.split()
        if len(tokens)<2 or not tokens[-2].isalpha() or tokens[-2] in BOUNDARY|AUX:continue
        if not s.spend():return
        yield Example(tokens[-2],2,x,x,y,ids)

