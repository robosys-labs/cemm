"""Language-independent source coverage, argument constraints and reference continuity."""
from __future__ import annotations
from dataclasses import dataclass
from collections import Counter
import re
from .journal import digest

# Inventory the source before any destructive lexical normalization. Preserve
# punctuation, symbols, spelling, repeated occurrences and whitespace offsets.
UNITS=re.compile(r"\w+(?:['’\-]\w+)*|[^\w\s]",re.UNICODE)

def inventory(text):
    return dict(text=text,units=[dict(start=m.start(),end=m.end(),surface=m.group(),
                links=[],syntax=[]) for m in UNITS.finditer(text)],claims={},references=[])

def link(book,indices,kind,*address):
    path=[kind,*address]
    for i in indices:
        if not 0<=i<len(book['units']):raise IndexError(i)
        row=book['units'][i]
        field='syntax' if kind=='syntax' else 'links'
        if path not in row[field]:row[field].append(path)

def valid_source(book,text):
    if text!=book['text']:return False
    actual=[(u['start'],u['end'],u['surface']) for u in book['units']]
    return actual==[(m.start(),m.end(),m.group()) for m in UNITS.finditer(text)]

def report(book):
    counts=Counter()
    rows=[]
    for u in book['units']:
        state=('unresolved' if u.get('gap') else 'linked' if u['links']
               else 'syntax' if u['syntax'] else 'unresolved')
        counts[state]+=1
        rows.append(dict(u,status=state))
    return dict(text=book['text'],units=rows,counts=dict(counts),
                accounted=valid_source(book,book['text']),
                targets_complete=bool(counts['linked']) and not counts['unresolved'],
                claims=book['claims'],references=book['references'])

def snapshot(operator,roles,sign,phase):
    return dict(operator=operator,roles=dict(roles),sign=sign,phase=phase)

def intact(k,uid,expected):
    event=k._event_index.get(uid)
    frame=k.frames.get('frame:'+uid)
    if event is None or frame is None:return False
    return (expected==snapshot(event.operator,event.roles,frame.polarity,frame.phase)
            and dict(frame.roles)==dict(event.roles))

def seal(book):
    return digest(book)

@dataclass(frozen=True,slots=True)
class Layout:
    """Constraints around a potential operator modifier or binary relator."""
    left_argument:bool
    right_argument:bool
    can_modify:bool
    can_relate:bool
    requires_patient:bool=False
    intransitive:bool=False
    patient_compatible:bool=False
    landmark_compatible:bool=False

    def candidates(self):
        options=set()
        if self.can_modify and not self.intransitive and self.left_argument!=self.right_argument:
            if not self.right_argument or self.patient_compatible or self.requires_patient:
                options.add('particle')
        if self.can_relate and self.right_argument:
            if self.left_argument or self.intransitive or self.landmark_compatible or not self.requires_patient:
                options.add('relation')
        # Positive semantic selection is stronger than an unconstrained port.
        if len(options)>1:
            if self.landmark_compatible and not self.patient_compatible:return ('relation',)
            if self.patient_compatible and not self.landmark_compatible:return ('particle',)
        return tuple(sorted(options))

def continuation(before,after,*,explicit,coordinated):
    """A coordinated predicate inherits the bearer only across an empty subject port."""
    if not coordinated or explicit or not before:return ()
    return tuple(i for i,(actor,patient) in enumerate(after)
                 if actor==before and patient is not None)

@dataclass(frozen=True,slots=True)
class Focus:
    identity:str
    incident:str
    actor:str|None
    port:str
    rank:int
    human:bool=False
    plural:bool=False
    viable:bool=True
    recipient:str|None=None
    confidence:float=1.

def antecedents(rows,actor,*,plural=False,subject=False,exclude=()):
    """Rank compatible role occurrences. Preserve every equally supported identity.
    Lower rank is more recent. Reject a same-participant object by default.
    """
    choices={}
    for row in rows:
        if (not row.viable or row.identity in exclude or row.plural!=plural or
                not subject and actor==row.identity or not plural and row.human):continue
        if row.port not in ('actor','item','patient','to','location','instrument'):continue
        patient=row.port in ('item','patient')
        continuity=(subject and row.port=='actor' or
                    not subject and patient and actor and actor in (row.actor,row.recipient))
        # Continuity is a recency-scaled preference, not an absolute tier:
        # a same-actor patient many claims back must not outrank the item
        # dropped in the immediately preceding claim (``picked it up``
        # after ``dropped the flesh``).
        priority=(0 if continuity and row.rank<=3 else 1 if patient or row.port=='actor' else 2,
                  -row.confidence,row.rank,
                  0 if subject or patient else 1)
        if row.identity not in choices or priority<choices[row.identity][0]:
            choices[row.identity]=(priority,row)
    if not choices:return ()
    best=min(p for p,_ in choices.values())
    return tuple(row for p,row in choices.values() if p==best)

def reverse(k,book,uid):
    """Project live bindings into original character spans, including claims
    with no legacy nominal anchors. Keep missing material separate from
    broken links so partial evidence is never reported as a full reading.
    """
    from .reconstruction import realizations
    import unicodedata
    grouped={}
    for u in book['units']:
        for kind,incident,*args in u['links']:
            if incident==uid:grouped.setdefault((kind,*args),[]).append(u)
    event=k._event_index.get(uid)
    frame=k.frames.get('frame:'+uid)
    edges=[]
    lost=[]
    for (kind,*args),units in grouped.items():
        valid=bool(event and frame)
        if valid and kind=='predicate':valid=event.operator==args[0]
        elif valid and kind=='polarity':valid=frame.polarity==args[0]
        elif valid:
            port,x,*rest=args
            root=event.roles.get(port)
            if kind=='member':valid=x in dict(k.collection_members(root,minimum=1.))
            else:valid=x==root
            if kind in ('role','member'):
                surface=' '.join(u['surface'] for u in units)
                name=unicodedata.normalize('NFC',surface).casefold().replace('’',"'")
                lexical=name in realizations(k,x)
                if not lexical and kind=='role':
                    # A definite description is reversible through its native
                    # property edge even when it is not a permanent alias of
                    # the bearer.  Use the same occurrence-scoped witness as
                    # reconstruction.project so forward account checking and
                    # inverse proof replay cannot disagree.
                    from .reconstruction import described
                    lexical=described(k,uid,port,x,surface)
                valid=valid and lexical
            elif kind=='reference':valid=valid and x in k.entities
            elif kind=='quantity':valid=valid and k.scalars.get(x)==rest[0]
            elif kind=='coordination':valid=valid and root in k.collections
            elif kind!='member':valid=False
        if not valid:lost.append((kind,*args))
        else:edges.extend((kind,u['start'],u['end'],*args) for u in units)
    return dict(witnesses=tuple(edges),broken=tuple(lost))

def local_host(spans,boundary):
    """An immediately adjacent complete nominal owns its postmodifier.
    Competing hosts ending at the same boundary must remain unresolved.
    """
    hosts={port for port,start,end in spans if start<end==boundary}
    return next(iter(hosts)) if len(hosts)==1 else None
