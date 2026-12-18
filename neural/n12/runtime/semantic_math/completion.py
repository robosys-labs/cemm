"""Resolve addressed operands on a local reading cut. No lexicon, token order or model dependency."""
from dataclasses import dataclass
from .truth import Literal,atom,Evidence,Validity,project,Var
from .values import q

@dataclass(frozen=True)
class Port:
    address:object
    value:object
    site:int
    context:str='reading'

@dataclass(frozen=True)
class Frame:
    site:int
    operator:str
    fixed:tuple
    holes:tuple
    context:str='reading'
    positive:bool=True
    mode:str='attributed'

@dataclass(frozen=True)
class Resolution:
    state:str
    value:object=None
    sources:tuple=()
    literal:object=None
    missing:tuple=()

@dataclass(frozen=True)
class Restriction:
    state:str
    addresses:object

def assess_scope(focus,restrictions,requested=()):
    """Unknown reach remains restrictive. Relevance precedes strength, independent of input order."""
    flags={r.state for r in restrictions if r.addresses is None or not focus or not focus.isdisjoint(r.addresses)}
    if not flags:return 'clear'
    for state in ('conflict','pending','ambiguous','unknown'):
        if state in flags:return state
    if flags-{'denied','hypothetical'}:return 'unknown'
    if flags<=set(requested):return 'qualified'
    return 'denied' if 'denied' in flags-set(requested) else 'hypothetical'

def may_restrict(restrictions,requested_events,alternative_events,qualified=()):
    """A restriction on one proposal needs its own witness before it can veto a different reading."""
    if len(requested_events)!=1 or requested_events!=alternative_events:return False
    localized=[r for r in restrictions if r.addresses is not None]
    return assess_scope(requested_events,localized,qualified) in ('denied','hypothetical')

def complete(frame,ports,constraints,slot,opposition=()):
    """Only explicitly shared addresses propagate. A variable cannot invent a missing operand."""
    args=dict(frame.fixed);sites={frame.site}
    if len(args)!=len(frame.fixed) or len(dict(frame.holes))!=len(frame.holes):return Resolution('competing')
    if frame.mode!='attributed':return Resolution('hypothetical')
    if not frame.positive:return Resolution('denied')
    needed=set(constraints)|{slot}
    missing=[]
    for field,address in frame.holes:
        if field in args:return Resolution('competing')
        sources=[x for x in ports if x.address==address and x.context==frame.context and x.value is not None and not isinstance(x.value,Var)]
        if not sources:
            missing.append(field);continue
        terms={atom('op:designation',value=x.value) for x in sources}
        if len(terms)>1:return Resolution('competing')
        args[field]=sources[0].value;sites.add(sources[0].site)
    if missing or not needed<=args.keys():
        return Resolution('missing',missing=tuple(sorted(set(missing)|(needed-args.keys()))))
    if any(atom('op:designation',value=args[k])!=atom('op:designation',value=t) for k,t in constraints.items()):return Resolution('mismatch')
    if slot in constraints or any(isinstance(x,Var) for x in args.values()):return Resolution('invalid')
    value=Literal(atom(frame.operator,**args))
    # The signed substrate checks broad denials and scope after filling. No persisted assertions.
    at=q(0,'s')
    inputs=[value]+[l for ctx,l in opposition if ctx==frame.context and not l.positive]
    if len(inputs)>128:return Resolution('incomplete')
    ev=[Evidence('reading:'+str(i),l,frame.context,Validity(at),at,'source:cut','placement:cut',mode='attributed') for i,l in enumerate(inputs)]
    view=project(ev,[],frame.context,at,at,1)
    if not view.complete:return Resolution('incomplete')
    status=view.status(value.atom)
    if status!='supported':return Resolution(status)
    return Resolution(status,args[slot],tuple(sorted(sites)),value)

def reconsider(reach,*,live,settled,contested,aligned,likelihood,prior,anchored,combined):
    """Decision on a tentative reading only. No transition, admission or learned fact."""
    if not live:return 'unavailable'
    if contested:return 'contested'
    if reach not in ('clear','qualified'):return reach
    if settled and not combined:return 'settled'
    if not anchored:return 'unanchored'
    if not aligned:return 'unmatched'
    if likelihood<prior:return 'retain'
    return 'eligible'
