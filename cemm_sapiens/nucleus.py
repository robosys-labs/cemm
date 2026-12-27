"""Canonical entity/event/state belief kernel.

Language and perception are adapters.  This module owns identity, temporal
state, epistemic alternatives, learning credit and durable memory.  It has no
English vocabulary and no benchmark-specific features.
"""
from __future__ import annotations
from copy import deepcopy

from collections import defaultdict
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
from enum import Enum
from math import exp, fsum, log, prod
from typing import Iterable


EPSILON = 1e-9


def _immutable(raw):
    """Preserve hashability of nested evidence and learned terms across JSON."""
    if isinstance(raw,dict):
        return tuple(sorted((str(k),_immutable(v)) for k,v in raw.items()))
    if isinstance(raw,(list,tuple)):
        return tuple(_immutable(x) for x in raw)
    if isinstance(raw,(set,frozenset)):
        return tuple(sorted((_immutable(x) for x in raw),key=repr))
    return raw


def _related_source(value,source):
    return value==source or str(value).startswith(str(source)+'/')


def _softmax(rows):
    """Return stable normalized masses for ``(key, log_weight)`` rows."""
    rows=tuple(rows)
    if not rows:
        return ()
    peak=max(v for _,v in rows)
    mass=[(k,exp(v-peak)) for k,v in rows]
    total=fsum(v for _,v in mass)
    return tuple((k,v/total) for k,v in mass)


def _tokens(text):
    """Minimal form boundary; the language adapter may supply richer tokens."""
    out=[]
    word=[]
    for char in text.casefold():
        if char.isalnum() or char in "'-":
            word.append(char)
        elif word:
            out.append(''.join(word)); word=[]
    if word:
        out.append(''.join(word))
    return tuple(out)


class Epistemic(str, Enum):
    OBSERVED='observed'
    REPORTED='reported'
    REMEMBERED='remembered'
    INFERRED='inferred'
    PREDICTED='predicted'
    COUNTERFACTUAL='counterfactual'
    DENIED='denied'
    UNRESOLVED='unresolved'


_PHASES=frozenset(('intended','attempted','ongoing','completed','actual','prevented',
                   'hypothetical','habitual','result'))
_FACTUAL=frozenset((Epistemic.OBSERVED,Epistemic.REPORTED,Epistemic.INFERRED,Epistemic.REMEMBERED))


@dataclass(frozen=True, slots=True)
class Evidence:
    source: str
    channel: str
    reliability: float=1.
    detail: tuple=()

    def __post_init__(self):
        if not self.source or not 0. <= self.reliability <= 1.:
            raise ValueError('invalid evidence')
        object.__setattr__(self,'detail',_immutable(self.detail))


@dataclass(slots=True)
class EntityHypothesis:
    identity: str
    aliases: dict[str,float]=field(default_factory=dict)
    types: dict[str,float]=field(default_factory=dict)
    properties: dict[str,dict[str,float]]=field(default_factory=dict)
    evidence: list[Evidence]=field(default_factory=list)


@dataclass(slots=True)
class StateFluent:
    relation: str
    subject: str
    value: str
    start: int
    end: int | None
    epistemic: Epistemic
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    interpretation: str | None=None

    declared_end: int | None=None
    derived_from: str | None=None
    outcome: int | None=None
    dependencies: tuple[tuple[str,int],...]=()
    lineage: tuple=()
    qualifier: str=''
    polarity: int=1

    @property
    def key(self):
        return self.relation,self.subject

    def active(self,time):
        return self.start<=time and (self.end is None or time<=self.end)


@dataclass(slots=True)
class EventHypothesis:
    identity: str
    operator: str
    roles: dict[str,str]
    start: int
    end: int | None
    epistemic: Epistemic
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    causes: tuple[str,...]=()
    interpretation: str | None=None
    missing_roles: tuple[str,...]=()
    tense: str=''
    aspect: tuple[str,...]=()


@dataclass(frozen=True, slots=True)
class TemporalConstraint:
    left: str
    relation: str
    right: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int=1


@dataclass(frozen=True, slots=True)
class IdentityAlternative:
    mention: str
    options: tuple[tuple[str,float],...]
    evidence: tuple[Evidence,...]
    constraints: tuple=()


@dataclass(frozen=True, slots=True)
class OperatorAlternative:
    """Cross-situational meanings for one unfamiliar operation symbol."""
    form: str
    candidates: tuple[tuple[str,float],...]
    observations: int
    evidence: tuple[Evidence,...]
    updates: tuple[tuple[str,tuple[tuple[str,float],...]],...]=()


@dataclass(frozen=True, slots=True)
class TransitionSchema:
    name: str
    operator: str
    role_names: tuple[str,...]
    preconditions: tuple[tuple[str,str,str],...]
    effects: tuple[tuple[str,str,str],...]
    confidence: float
    sources: tuple[str,...]
    phase: str='outcome'
    duration: int | None=None
    goal_effects: tuple[tuple,...]=()
    alternatives: tuple[tuple[float,tuple[tuple,...]],...]=()


@dataclass(frozen=True, slots=True)
class RelationSchema:
    """Learned semantics of a relation, independent of its surface label."""
    relation: str
    arity: int=2
    functional: bool=False
    persistent: bool=True
    symmetric: bool=False
    transitive: bool=False
    inverse: str | None=None
    exclusive_values: tuple[tuple[str,...],...]=()
    sources: tuple[str,...]=()


@dataclass(frozen=True, slots=True)
class Mention:
    identity: str
    episode: int
    label: str
    bindings: tuple[tuple[str,float],...]
    features: tuple[tuple[str,str],...]=()
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class GoalHypothesis:
    identity: str
    owner: str
    constraints: tuple[tuple,...]
    status: str='active'
    parent: str | None=None
    confidence: float=1.
    evidence: tuple[Evidence,...]=()
    episode: int=1


@dataclass(frozen=True, slots=True)
class WorldDelta:
    assertions: tuple[tuple,...]=()
    events: tuple[tuple,...]=()
    goals: tuple[tuple,...]=()


@dataclass(frozen=True, slots=True)
class Interpretation:
    """One correlated language/perception-to-world hypothesis."""
    identity: str
    probability: float
    construction: str | None=None
    bindings: tuple[tuple[str,str],...]=()
    operators: tuple[tuple[str,str],...]=()
    roles: tuple[tuple[str,str],...]=()
    scope: tuple[str,...]=()
    modality: Epistemic=Epistemic.REPORTED
    delta: WorldDelta=WorldDelta()
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class QueryPlan:
    """Language-independent query over native entities, events and states.

    ``constraints`` are hard kernel terms (never relaxed).  ``soft``
    holds defeasible terms -- ('soft','role',event_var,role,value) and
    ('soft','state',relation,subject,value) -- evaluated three-valued
    (satisfied / contradicted / unknown) by partial execution; see
    AGENTS.md 'Query plans are defeasible by construction'."""
    select: tuple[str,...]
    constraints: tuple[tuple,...]
    aggregation: tuple | None=None
    answer_shape: str='scalar'
    max_assignments: int=65536
    soft: tuple=()

    def __post_init__(self):
        # Compiler routes splice argument prefixes into constraints;
        # enforce the partition mechanically: a ('soft', ...) tuple
        # is never a hard term.  Move any such terms to ``soft`` so
        # every construction site partitions exactly as expand_event
        # does, and a leaked soft term can never silently kill the
        # whole plan in the hard join.
        _leaked=[t for t in self.constraints if t and t[0]=='soft']
        if _leaked:
            object.__setattr__(self,'constraints',
                               tuple(t for t in self.constraints
                                     if not (t and t[0]=='soft')))
            _merged=list(self.soft)
            for _t in _leaked:
                if _t not in _merged:_merged.append(_t)
            object.__setattr__(self,'soft',tuple(_merged))


@dataclass(frozen=True, slots=True)
class QueryResult:
    value: object
    status: str
    probability: float
    bindings: tuple[tuple[str,object],...]=()
    evidence: tuple[Evidence,...]=()
    proofs: tuple[tuple[Evidence,...],...]=()
    truncated: bool=False
    # Per-soft-term coverage: ((term, 'satisfied'|'violated'|'unknown'), ...)
    coverage: tuple=()


@dataclass(frozen=True, slots=True)
class PartialObservation:
    """Uncommitted clause content retained when reconstruction is incomplete.

    ``tokens`` keeps the ordered, locally typed percept.  A flat concept bag
    cannot distinguish apposition from possession or a destination from a
    person merely mentioned in the same clause; preserving this weak
    structure lets later learning finish the interpretation without rereading
    the source string.
    """
    identity: str
    episode: int
    time: int
    concepts: tuple[str,...]
    source: str
    tokens: tuple[tuple[str,tuple[str,...]],...]=()
    confidence: float=1.
    status: str='unresolved'


@dataclass(frozen=True, slots=True)
class SemanticFrame:
    """Modality-independent predicate proposed about one bounded episode."""
    identity: str
    predicate: str
    roles: tuple[tuple[str,str],...]
    time: int
    end: int | None
    phase: str
    modality: Epistemic
    polarity: int
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    parent: str | None=None
    interpretation: str | None=None
    missing_roles: tuple[str,...]=()
    tense: str=''
    aspect: tuple[str,...]=()
    quantities: tuple[tuple[str,str,str|None],...]=()
    shades: tuple[tuple[str,str],...]=()
    attributes: tuple[tuple[str,str],...]=()


@dataclass(frozen=True, slots=True)
class ContentFrameLink:
    """A scoped proposition licensed by another semantic frame.

    Both endpoints are frame identities.  ``factuality`` describes whether
    the child is asserted in the document world; it is deliberately separate
    from the child's phase and from the evidence channel.  ``surface`` keeps
    the source-owned realization available for faithful answers without
    changing the canonical predicate stored on the child frame.
    """
    identity: str
    parent: str
    child: str
    owner: str
    mode: str
    factuality: str
    world: str
    control: str
    temporal: str
    surface: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class AspectLink:
    """Phase operator over a re-entrant event frame."""
    identity: str
    operator: str
    content: str
    phase: str
    controller: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class InventoryFluent:
    """Stable item/container identity whose amount changes through time.

    Numeric values remain in :class:`QuantityFluent`; ownership and custody
    remain ordinary states.  This record supplies the missing stable subject
    that allows those histories to survive actor and owner changes.
    """
    identity: str
    item_kind: str
    container: str
    batch: str
    world: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class CausalLink:
    """Directed explanatory or motivational dependency between native rows."""
    identity: str
    cause: str
    effect: str
    kind: str
    direction: int
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class ConditionalRule:
    """A scoped relation between a situation and one or more consequences.

    Conditions are not causes and are not asserted as presently true.  The
    rule stores references to native frames so identity, modality, polarity
    and provenance remain available to inference and counterfactual use.
    """
    identity: str
    antecedents: tuple[str,...]
    consequents: tuple[str,...]
    mode: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(slots=True)
class QuantityFluent:
    """Time-bounded exact value or uncertain magnitude interval."""
    identity: str
    subject: str
    dimension: str
    value: float
    lower: float
    upper: float
    unit: str
    start: int
    end: int | None
    exact: bool
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    dependencies: tuple[tuple[str,int],...]=()
    lineage: tuple=()
    event: str=''
    role: str=''

    def active(self,time):
        return self.start<=time and (self.end is None or time<=self.end)


@dataclass(frozen=True, slots=True)
class NumericTransition:
    identity: str
    operator: str
    subject: str
    dimension: str
    amount: float
    unit: str
    before: float | None
    after: float
    time: int
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    qid: str | None=None
    spread: float=0.
    exact: bool=True
    materialized: bool=True
    dependencies: tuple[tuple[str,int],...]=()
    lineage: tuple=()
    event: str=''
    role: str=''


@dataclass(frozen=True, slots=True)
class CollectionHypothesis:
    identity: str
    members: tuple[tuple[str,float],...]
    mode: str
    closed: bool
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class PerspectiveLink:
    """A member's access to a collective event or state without identity merge."""
    identity: str
    group: str
    member: str
    mode: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class PathStep:
    """One ordered place in a movement path, independently addressable."""
    identity: str
    event: str
    mover: str
    place: str
    stage: str
    index: int
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int
    qualifier: str=''


@dataclass(frozen=True, slots=True)
class OrdinalConstraint:
    """An entity's position within an explicitly scoped sequence."""
    identity: str
    subject: str
    index: int
    scope: str
    role: str
    relation: str
    event: str
    confidence: float
    evidence: tuple[Evidence,...]
    episode: int


@dataclass(frozen=True, slots=True)
class RoleConstraint:
    predicate: str
    role: str
    types: tuple[tuple[str,float],...]
    direction: str
    successes: float
    failures: float
    sources: tuple[str,...]


@dataclass(frozen=True, slots=True)
class EventBoundary:
    identity: str
    episode: int
    time: int
    kind: str
    cues: tuple[str,...]
    confidence: float
    evidence: tuple[Evidence,...]


@dataclass(frozen=True, slots=True)
class Episode:
    identity: int
    entity_ids: tuple[str,...]
    state_range: tuple[int,int]
    event_range: tuple[int,int]
    started: int
    ended: int
    setting: tuple[tuple[str,str],...]=()
    goals: tuple[str,...]=()
    boundary_cues: tuple[str,...]=()
    viewpoint: str | None=None


@dataclass(frozen=True, slots=True)
class Ranked:
    value: str | None
    status: str
    alternatives: tuple[tuple[str,float],...]
    channels: tuple[tuple[str,str],...]=()


@dataclass(frozen=True, slots=True)
class MeaningHypothesis:
    operator: str
    roles: tuple[tuple[str,str],...]
    probability: float
    evidence: tuple[Evidence,...]=()


@dataclass(frozen=True, slots=True)
class LearningSignal:
    source: str
    discrepancy: str
    prediction: tuple=()
    observation: tuple=()
    context: tuple=()


@dataclass(frozen=True, slots=True)
class LearningTransaction:
    source: str
    prior: tuple
    observation: tuple
    posterior: tuple
    prediction_error: float
    credit: tuple[tuple[str,float],...]


class LearningController:
    """Source-retractable prediction-error dispatch and repair trace."""
    def __init__(self):
        self.events={}
        self.handlers={}
        self.transactions={}

    def register(self,discrepancy,handler):
        self.handlers[discrepancy]=handler

    def observe(self,signal):
        if not isinstance(signal,LearningSignal) or not signal.source:
            raise ValueError('invalid learning signal')
        outcome=None
        handler=self.handlers.get(signal.discrepancy)
        if handler is not None:
            outcome=handler(signal)
        self.events[signal.source]=(signal,outcome)
        return outcome

    def transact(self,source,prior,observation,posterior,credit=()):
        """Record one prediction-observation-credit transaction.

        ``prior`` and ``posterior`` are distributions over the same labels.
        Error is total variation distance, a bounded architecture-neutral
        surprise signal. Component-specific handlers consume the credit map.
        """
        if not source:
            raise ValueError('learning transaction needs source')
        before=dict(prior); after=dict(posterior)
        labels=set(before)|set(after)
        error=.5*fsum(abs(float(before.get(x,0.))-float(after.get(x,0.)))
                         for x in labels)
        row=LearningTransaction(str(source),tuple(prior),tuple(observation),
                                tuple(posterior),error,
                                tuple((str(k),float(v)) for k,v in credit))
        self.transactions[source]=row
        return row

    def retract(self,source):
        changed=self.events.pop(source,None) is not None
        changed=self.transactions.pop(source,None) is not None or changed
        return changed

    def export(self):
        return {'events':[asdict(signal) for signal,_ in self.events.values()],
                'transactions':[asdict(x) for x in self.transactions.values()]}

    @classmethod
    def load(cls,data):
        model=cls()
        for row in data.get('events',()):
            row=dict(row)
            for key in ('prediction','observation','context'):
                row[key]=_immutable(row.get(key,()))
            signal=LearningSignal(**row)
            model.events[signal.source]=(signal,None)
        for raw in data.get('transactions',()):
            row=dict(raw)
            for key in ('prior','observation','posterior','credit'):
                row[key]=_immutable(row.get(key,()))
            item=LearningTransaction(**row); model.transactions[item.source]=item
        return model


class FactorRanker:
    """Mixture of conditionally normalized evidence channels.

    Raw scores are compared only inside their originating channel.  Channel
    reliability is a source-retractable Beta posterior learned from feedback.
    This prevents unrelated score scales from being normalized together.
    """
    def __init__(self):
        self.events={}

    def reliability(self,channel):
        yes=no=1.
        for _,(name,hit,weight) in self.events.items():
            if name==channel:
                yes+=weight*hit
                no+=weight*(1.-hit)
        return yes/(yes+no)

    def combine(self,groups,minimum=.5):
        """Combine ``(channel, {value: log_weight})`` distributions."""
        votes=defaultdict(float)
        origins={}
        usable=[]
        for channel,scores in groups:
            scores={str(k):float(v) for k,v in scores.items() if k is not None}
            if not scores:
                continue
            local=_softmax(scores.items())
            reliability=self.reliability(channel)
            usable.append((channel,reliability))
            for value,mass in local:
                votes[value]+=reliability*mass
                origins.setdefault(value,[]).append(channel)
        total=fsum(votes.values())
        if not total:
            return Ranked(None,'unknown',())
        ordered=tuple(sorted(((k,v/total) for k,v in votes.items()),
                             key=lambda row:(-row[1],row[0])))
        value,probability=ordered[0]
        # This is a decision-utility boundary, not a candidate score.  A
        # plurality below one half remains explicitly ambiguous.
        ambiguous=len(ordered)>1 and probability<=minimum
        return Ranked(None if ambiguous else value,
                      'ambiguous' if ambiguous else 'supported',ordered,
                      tuple((value,c) for c in origins.get(value,())))

    def learn(self,source,channel,success,weight=1.):
        if not source or not channel or not 0.<=success<=1. or weight<=0.:
            raise ValueError('invalid ranking feedback')
        self.events[source]=(channel,float(success),float(weight))

    def retract(self,source):
        return self.events.pop(source,None) is not None

    def export(self):
        return {'events':[[s,c,h,w] for s,(c,h,w) in self.events.items()]}

    @classmethod
    def load(cls,data):
        model=cls()
        for source,channel,hit,weight in data.get('events',()):
            model.learn(source,channel,hit,weight)
        return model


@dataclass(frozen=True, slots=True)
class Construction:
    name: str
    pattern: tuple[str,...]
    roles: tuple[str,...]
    sources: tuple[str,...]
    successes: float=1.
    failures: float=1.


class GrammarMemory:
    """Learn surface-to-role constructions from labelled examples.

    Lessons use ordinary grammatical roles rather than internal semantic
    trees.  Slots may span multiple tokens.  Competing constructions remain
    alternatives and are ranked by their own observed transfer reliability.
    """
    def __init__(self):
        self.constructions={}

    @staticmethod
    def _locate(tokens,value,used):
        needle=_tokens(value)
        if not needle:
            return None
        for start in range(len(tokens)-len(needle)+1):
            span=range(start,start+len(needle))
            if not any(i in used for i in span) and tokens[start:start+len(needle)]==needle:
                return start,start+len(needle)
        return None

    def teach(self,text,roles,source,name=None):
        if not source or not roles or 'operator' not in roles:
            raise ValueError('grammar lesson requires source and operator')
        tokens=_tokens(text)
        spans=[]; used=set()
        for role,value in sorted(roles.items(),key=lambda row:-len(_tokens(row[1]))):
            located=self._locate(tokens,value,used)
            if located is None:
                raise ValueError(f'role not found in lesson: {role}')
            a,b=located; spans.append((a,b,role)); used.update(range(a,b))
        pattern=[]; i=0
        for a,b,role in sorted(spans):
            pattern.extend(tokens[i:a]); pattern.append('<'+role+'>'); i=b
        pattern.extend(tokens[i:])
        key=tuple(pattern)
        identity=name or 'construction:'+sha256(repr(key).encode()).hexdigest()[:24]
        prior=self.constructions.get(identity)
        sources=tuple(dict.fromkeys((*(prior.sources if prior else ()),source)))
        self.constructions[identity]=Construction(identity,key,tuple(roles),sources,
                                                   prior.successes if prior else 1.,
                                                   prior.failures if prior else 1.)
        return identity

    @staticmethod
    def _match(pattern,tokens):
        slots={}
        def visit(pi,ti):
            if pi==len(pattern):
                return ti==len(tokens)
            item=pattern[pi]
            if not item.startswith('<'):
                return ti<len(tokens) and tokens[ti]==item and visit(pi+1,ti+1)
            role=item[1:-1]
            # Adjacent slots require ordinary backtracking; jumping directly
            # to the next literal would greedily merge subject and operator.
            for end in range(ti+1,len(tokens)+1):
                slots[role]=' '.join(tokens[ti:end])
                if visit(pi+1,end):
                    return True
            slots.pop(role,None)
            return False
        return dict(slots) if visit(0,0) else None

    def parse(self,text):
        tokens=_tokens(text)
        rows=[]
        for construction in self.constructions.values():
            roles=self._match(construction.pattern,tokens)
            if roles is not None:
                probability=construction.successes/(construction.successes+construction.failures)
                rows.append((roles,log(max(EPSILON,probability)),construction.name))
        return tuple(sorted(rows,key=lambda row:-row[1]))

    def feedback(self,name,success):
        old=self.constructions[name]
        self.constructions[name]=Construction(old.name,old.pattern,old.roles,old.sources,
            old.successes+float(bool(success)),old.failures+float(not success))

    def retract(self,source):
        changed=False
        for name,row in tuple(self.constructions.items()):
            if source not in row.sources:
                continue
            changed=True
            sources=tuple(s for s in row.sources if s!=source)
            if sources:
                self.constructions[name]=Construction(row.name,row.pattern,row.roles,sources,
                                                       row.successes,row.failures)
            else:
                del self.constructions[name]
        return changed

    def export(self):
        return {'constructions':[asdict(x) for x in self.constructions.values()]}

    @classmethod
    def load(cls,data):
        model=cls()
        for row in data.get('constructions',()):
            row=dict(row)
            for key in ('pattern','roles','sources'):
                row[key]=tuple(row[key])
            item=Construction(**row); model.constructions[item.name]=item
        return model


class BeliefKernel:
    """Durable, modality-independent native meaning and learning substrate."""
    def __init__(self,beam=32):
        if beam<1:
            raise ValueError('positive beam required')
        self.beam=beam
        self.identity_domains={}
        self.identity_worlds={}
        self.entities={}
        self.states=[]
        self.events=[]
        self.temporal=[]
        self.alternatives={}
        self.operator_alternatives={}
        self.schemas={}
        self.relation_schemas={}
        self.episodes=[]
        self.mentions={}
        self.bindings={}
        self.goals={}
        self.interpretations={}
        self.lexicon={}
        self.partials={}
        self.frames={}
        self.content_links=[]
        self.aspects=[]
        self.inventories={}
        self.causes={}
        self.conditionals={}
        self.quantities=[]
        self.numeric_transitions=[]
        self.collections={}
        self.perspectives=[]
        self.paths=[]
        self.ordinals=[]
        self.schema_projections=[]
        self.role_constraints={}
        self.boundaries=[]
        self.ranker=FactorRanker()
        self.grammar=GrammarMemory()
        self.learning=LearningController()
        self._entity_serial=0
        self._event_serial=0
        self._episode=0
        self._clock=0
        self._episode_start=(0,0)
        self._mention_serial=0
        self._goal_serial=0
        self._interpretation_serial=0
        self._partial_serial=0
        self._frame_serial=0
        self._content_serial=0
        self._aspect_serial=0
        self._inventory_serial=0
        self._cause_serial=0
        self._conditional_serial=0
        self._quantity_serial=0
        self._numeric_serial=0
        self._collection_serial=0
        self._perspective_serial=0
        self._path_serial=0
        self._ordinal_serial=0
        self._boundary_serial=0
        self._external={}
        self._episode_external={}
        self._seen=set()
        self._state_index=defaultdict(list)
        self._negative_index=defaultdict(list)
        self._event_index={}
        self._group_index=defaultdict(list)
        self._world_groups={}
        self.predicate_aliases={}
        self.scalars={}
        self.readings={}
        self.accounts={}
        self.account_seals={}
        self.accumulators=set()
        self.enclosures=set()
        self.destinations=set()
        self._lessons=[]
        self._binding_base={}
        self._binding_factors={}
        self._aliases=[]
        self._types_log=[]
        self._derived_goals={}
        self._goal_revisions=[]
        self._grammar_feedbacks=[]
        self._wire_learning()
        self.begin_episode()

    def _rank_feedback(self,signal):
        context=dict(signal.context)
        self.ranker.learn(signal.source,context['channel'],
                          float(context['success']),float(context.get('weight',1.)))
        return 'ranker_updated'

    def _grammar_feedback(self,signal):
        context=dict(signal.context)
        self.grammar.feedback(context['construction'],bool(context['success']))
        self._grammar_feedbacks.append((signal.source,context['construction'],bool(context['success'])))
        return 'grammar_updated'

    def _wire_learning(self):
        # Bound methods are rebound to the branch by deepcopy. Closures retain
        # the parent object, which would let hypothetical learning escape.
        self.learning.register('candidate_rank',self._rank_feedback)
        self.learning.register('construction_transfer',self._grammar_feedback)

    def learn_ranking(self,source,channel,success,weight=1.):
        return self.learning.observe(LearningSignal(source,'candidate_rank',
            context=(('channel',channel),('success',float(success)),('weight',float(weight)))))

    @property
    def episode(self):
        return self._episode

    @property
    def now(self):
        return self._clock

    def begin_episode(self):
        self._episode+=1
        self._clock=0
        self._episode_start=(len(self.states),len(self.events))
        return self._episode

    def end_episode(self):
        a,b=self._episode_start
        if a==len(self.states) and b==len(self.events):
            return None
        ids={s.subject for s in self.states[a:]}
        ids.update(s.value for s in self.states[a:] if s.value in self.entities)
        ids.update(x for e in self.events[b:] for x in e.roles.values())
        episode=Episode(self._episode,tuple(sorted(ids)),(a,len(self.states)),
                        (b,len(self.events)),0,self._clock,
                        goals=tuple(g.identity for g in self.goals.values()
                                    if any(e.episode==self._episode and
                                           g.owner in e.roles.values()
                                           for e in self.events[b:])))
        self.episodes.append(episode)
        return episode

    def tick(self,value=None):
        self._clock=max(self._clock+1,self._clock if value is None else int(value))
        return self._clock

    def new_entity(self,label=None,types=(),evidence=()):
        identity='e'+str(self._entity_serial); self._entity_serial+=1
        entity=EntityHypothesis(identity)
        self.entities[identity]=entity
        if label:
            self.alias(identity,label,1.,evidence)
        for kind in types:
            self.add_type(identity,kind,evidence=evidence)
        return identity

    def add_type(self,identity,kind,confidence=1.,evidence=()):
        if identity not in self.entities or not kind or not 0.<confidence<=1.:
            raise ValueError('invalid type')
        entity=self.entities[identity]
        key=str(kind)
        entity.types[key]=max(confidence,entity.types.get(key,0.))
        entity.evidence.extend(e for e in evidence if e not in entity.evidence)
        self._types_log.append((identity,key,float(confidence),tuple(evidence)))

    def alias(self,identity,label,confidence=1.,evidence=()):
        if identity not in self.entities or not label or not 0.<confidence<=1.:
            raise ValueError('invalid alias')
        entity=self.entities[identity]
        key=str(label).casefold()
        entity.aliases[key]=max(confidence,entity.aliases.get(key,0.))
        entity.evidence.extend(x for x in evidence if x not in entity.evidence)
        self._aliases.append((identity,key,float(confidence),tuple(evidence)))

    def candidates(self,label):
        key=str(label).casefold()
        rows=[]
        for identity,entity in self.entities.items():
            if key in entity.aliases:
                rows.append((identity,entity.aliases[key]))
        return tuple(sorted(rows,key=lambda row:-row[1]))

    def external_entity(self,key,label=None,types=(),evidence=(),*,persistent=True):
        """Resolve a stable external identifier without making episodes identities.

        Adapter-local handles use ``persistent=False`` and become mentions whose
        entity bindings can survive or split across episodes. Sensor track IDs
        and explicit application IDs use the persistent path.
        """
        table=self._external if persistent else self._episode_external
        pair=str(key) if persistent else (self._episode,str(key))
        if pair not in table:
            table[pair]=self.new_entity(label or str(key),types,evidence)
        else:
            if label:self.alias(table[pair],label,1.,evidence)
            for kind in types:self.add_type(table[pair],kind,evidence=evidence)
        return table[pair]

    def mention(self,key,label,options=(),features=(),evidence=()):
        """Create an episode-local mention with reversible durable bindings."""
        mention_id='m'+str(self._mention_serial); self._mention_serial+=1
        rows={str(i):float(p) for i,p in options if i in self.entities and p>0.}
        if not rows:
            candidates=self.candidates(label)
            if len(candidates)==1:
                rows={candidates[0][0]:.75}
            fresh=self.new_entity(label,(),evidence)
            rows[fresh]=max(rows.get(fresh,0.),.25 if len(rows) else 1.)
        masses=_softmax((i,log(max(EPSILON,p))) for i,p in rows.items())
        item=Mention(mention_id,self._episode,str(label),masses,
                     tuple((str(k),str(v)) for k,v in features),tuple(evidence))
        self.mentions[mention_id]=item
        self.bindings[mention_id]=masses
        self._episode_external[self._episode,str(key)]=mention_id
        return mention_id

    def binding_options(self,identity):
        if identity in self.bindings:
            return self.bindings[identity]
        if identity in self.entities:
            # Copular identification licenses substitutability, unlike class
            # membership.  Traverse only current, positive, factual identity
            # fluents, preserving identity alternatives elsewhere.
            found={identity:1.}; agenda=[identity]
            while agenda:
                current=agenda.pop()
                for row in self.states:
                    if (row.relation!='identity' or row.episode!=self._episode or
                            not row.active(self._clock) or row.epistemic not in _FACTUAL or
                            row.polarity<0):
                        continue
                    other=(row.value if row.subject==current else
                           row.subject if row.value==current else None)
                    if other in self.entities and other not in found:
                        found[other]=found[current]*row.confidence; agenda.append(other)
            # These are co-denoting identities, not competing alternatives;
            # a certain equivalence must not become two 0.5 hypotheses merely
            # because both labels remain addressable.
            return tuple(found.items())
        return ()

    def _refresh_binding(self,mention):
        base,ev=self._binding_base[mention]
        scores={identity:log(max(EPSILON,p)) for identity,p in base}
        for source,values in self._binding_factors.get(mention,{}).items():
            weights=dict(values)
            for identity in scores:
                scores[identity]+=log(max(EPSILON,weights.get(identity,EPSILON)))
            ev=(*ev,Evidence(source,'reference'))
        rows=_softmax(scores.items()) if self._binding_factors.get(mention) else base
        self.bindings[mention]=rows
        if mention in self.mentions:
            self.mentions[mention]=replace(self.mentions[mention],bindings=rows,evidence=ev)
        if mention in self.alternatives:
            self.alternatives[mention]=replace(self.alternatives[mention],options=rows,evidence=ev)
        return rows

    def update_binding(self,mention,likelihoods,source):
        if mention not in self.bindings or not source:
            raise ValueError('unknown mention binding')
        base=self.mentions.get(mention,self.alternatives.get(mention))
        self._binding_base.setdefault(mention,(self.bindings[mention],base.evidence if base else ()))
        factors=self._binding_factors.setdefault(mention,{})
        factors[str(source)]=tuple((identity,float(weight)) for identity,weight in dict(likelihoods).items())
        return self._refresh_binding(mention)

    def open_identity(self,mention,options,evidence=(),constraints=()):
        rows=_softmax((x,log(max(EPSILON,p))) for x,p in options.items())
        if not rows:raise ValueError('identity needs alternatives')
        ev=tuple(dict.fromkeys((*getattr(self.mentions.get(mention),'evidence',()),*evidence)))
        self.alternatives[mention]=IdentityAlternative(mention,rows,ev,tuple(constraints))
        self._binding_base[mention]=(rows,ev)
        return self._refresh_binding(mention)

    def resolve_identity(self,mention,extra=()):
        options=self.bindings[mention]
        if not extra:return options
        scores={x:log(max(EPSILON,p)) for x,p in options}
        for identity,likelihood in extra:
            if identity in scores:scores[identity]+=log(max(EPSILON,float(likelihood)))
        return _softmax(scores.items())

    def teach_relation(self,relation,*,arity=2,functional=False,persistent=True,
                       symmetric=False,transitive=False,inverse=None,
                       exclusive_values=(),source):
        if not relation or not source or arity<1:
            raise ValueError('invalid relation schema')
        old=self.relation_schemas.get(str(relation))
        sources=tuple(dict.fromkeys((*(old.sources if old else ()),str(source))))
        row=RelationSchema(str(relation),int(arity),bool(functional),bool(persistent),
                           bool(symmetric),bool(transitive),
                           None if inverse is None else str(inverse),
                           tuple(tuple(str(v) for v in group)
                                 for group in exclusive_values),sources)
        self.relation_schemas[row.relation]=row
        self._lessons.append(('relation',str(source),replace(row,sources=(str(source),))))
        if not old or old.functional!=row.functional:
            for (rel,_),rows in self._state_index.items():
                if rel==row.relation:self._intervals(rows)
        return row

    def relation_schema(self,relation):
        # Unknown relations are additive. Functionality must be learned/taught.
        return self.relation_schemas.get(str(relation),RelationSchema(str(relation)))

    def clarification(self):
        """Return the unresolved mention with greatest expected information gain."""
        best=None
        for mention,alternative in self.alternatives.items():
            options=self.resolve_identity(mention)
            uncertainty=-fsum(p*log(max(EPSILON,p)) for _,p in options)
            row=(uncertainty,mention,options,alternative.constraints)
            if best is None or row[0]>best[0]:
                best=row
        if best is None:
            return None
        uncertainty,mention,options,constraints=best
        return {'mention':mention,'options':options,'information_gain':uncertainty,
                'constraints':constraints}

    def _intervals(self,rows):
        """Effective intervals are a view over asserted validity, never destructive edits."""
        if not rows:return
        functional=self.relation_schema(rows[0].relation).functional
        next_tick={};previous={};unconditional={}
        for row in sorted(rows,key=lambda x:-x.start):
            row.end=row.declared_end
            if not functional or row.epistemic not in _FACTUAL or row.polarity<0:continue
            key=(row.episode,row.interpretation,row.dependencies)
            if previous.get(key)!=row.start:
                next_tick[key]=previous.get(key)
                previous[key]=row.start
            # A definite successor supersedes prior interpretations in every
            # world. A conditional successor must remain branch-local.
            history=unconditional.setdefault(row.episode,[])
            if row.interpretation is None and not row.dependencies and row.outcome is None:
                if not history or history[-1]!=row.start:history.append(row.start)
            cuts=[x for x in (next_tick[key],*history[-2:]) if x is not None and x>row.start]
            if cuts:
                cutoff=min(cuts)-1
                row.end=cutoff if row.end is None else min(row.end,cutoff)

    def _opposed(self,row,time):
        return any(other.episode==row.episode
                   and other.active(time) and other.value==row.value
                   and other.polarity<0
                   and (other.interpretation is None or other.interpretation==row.interpretation)
                   for other in self._negative_index.get(row.key,()))

    def add_state(self,relation,subject,value,*,time=None,end=None,
                  epistemic=Epistemic.OBSERVED,confidence=1.,evidence=(),
                  interpretation=None,derived_from=None,outcome=None,dependencies=(),lineage=(),
                  polarity=None):
        if (subject not in self.entities and subject not in self.bindings) or not relation or not 0.<confidence<=1.:
            raise ValueError('invalid state')
        start=self._clock if time is None else int(time)
        if end is not None and end<start:raise ValueError('invalid interval')
        mode=Epistemic(epistemic)
        polarity=(-1 if mode==Epistemic.DENIED else 1) if polarity is None else int(polarity)
        if polarity not in (-1,1):raise ValueError('invalid state polarity')
        row=StateFluent(str(relation),subject,str(value),start,end,mode,
                        float(confidence),tuple(evidence),self._episode,interpretation,end,derived_from,outcome,
                        tuple(dependencies),tuple(lineage),'',polarity)
        self.states.append(row)
        rows=self._state_index[row.key]
        rows.append(row)
        if row.polarity<0:self._negative_index[row.key].append(row)
        if self.relation_schema(row.relation).functional and row.epistemic in _FACTUAL and row.polarity>0:
            # Ordered deterministic timelines make up most writes and need only
            # close the previous interval. Correct out-of-order or tied rows by replay.
            if len(rows)>1:
                prev=rows[-2]
                if (row.interpretation is None and prev.interpretation is None and
                    row.outcome is None and prev.outcome is None and not row.dependencies and not prev.dependencies and prev.episode==row.episode
                    and prev.epistemic in _FACTUAL and prev.polarity>0 and prev.start<row.start and
                    (len(rows)==2 or rows[-3].start<prev.start) and
                    prev.end==prev.declared_end):
                    prev.end=start-1 if prev.end is None else min(prev.end,start-1)
                else:self._intervals(rows)
        if (value in self.entities and subject in self.entities and row.epistemic in _FACTUAL
                and row.polarity>0 and not row.dependencies):
            self.entities[subject].properties.setdefault(str(relation),{})[value]=confidence
        return row

    def state(self,relation,subject,*,time=None,epistemic=None,episodes=None,polarity=None):
        clock=self._clock if time is None else int(time)
        allowed=_FACTUAL if epistemic is None else {Epistemic(x) for x in epistemic}
        wanted_polarity=1 if epistemic is None and polarity is None else polarity
        if episodes is None:episodes=(self._episode,)
        subjects={x for x,_ in self.binding_options(subject)} or {subject}
        rows=[x for x in self.states
              if x.relation==relation and any(s in subjects for s,_ in self.binding_options(x.subject))
              and x.active(clock) and (allowed is None or x.epistemic in allowed)
              and (time is not None or x.declared_end is None)
              and (wanted_polarity is None or x.polarity==wanted_polarity)
              and (episodes is None or x.episode in episodes)]
        total=fsum(x.confidence for x in rows)
        return tuple(sorted(((x.value,x.confidence/total,x) for x in rows),
                            key=lambda row:-row[1])) if total else ()

    def recall_state(self,relation,subject,epistemic=None):
        """Retrieve the most recent episodic value without sharing clocks."""
        allowed=None if epistemic is None else {Epistemic(x) for x in epistemic}
        for episode in reversed(self.episodes):
            a,b=episode.state_range
            rows=[x for x in self.states[a:b] if x.relation==relation and
                  x.subject==subject and x.end is None and
                  x.polarity>0 and
                  (allowed is None or x.epistemic in allowed)]
            total=fsum(x.confidence for x in rows)
            if total:
                return tuple(sorted(((x.value,x.confidence/total,x) for x in rows),
                                    key=lambda row:-row[1]))
        return ()

    def add_event(self,operator,roles,*,time=None,end=None,epistemic=Epistemic.OBSERVED,
                  confidence=1.,evidence=(),identity=None,causes=(),interpretation=None,
                  phase=None,parent=None,missing_roles=(),tense='',aspect=(),polarity=None,execute=True,
                  quantities=(),shades=(),attributes=()):
        if (not operator or not roles or any(v not in self.entities and v not in self.bindings
                                             for v in roles.values())):
            raise ValueError('invalid event')
        if phase is not None and phase not in _PHASES:raise ValueError('invalid event phase')
        if not 0.<confidence<=1.:raise ValueError('invalid event confidence')
        if identity is None:
            while 'v'+str(self._event_serial) in self._event_index:self._event_serial+=1
            identity='v'+str(self._event_serial)
        if identity in self._event_index:
            prior=self._event_index[identity]
            when=self._clock if time is None else int(time)
            frame=self.frames['frame:'+identity]
            if (prior.episode==self.episode and prior.operator==operator and prior.roles==roles
                and prior.start==when and prior.end==end and prior.epistemic==Epistemic(epistemic)
                and prior.interpretation==interpretation and prior.evidence==tuple(evidence)
                and prior.confidence==confidence and tuple(causes)==prior.causes
                and prior.missing_roles==tuple(dict.fromkeys(str(x) for x in missing_roles))
                and prior.tense==str(tense) and prior.aspect==tuple(dict.fromkeys(str(x) for x in aspect))
                and frame.quantities==tuple(tuple(x) for x in quantities)
                and frame.shades==tuple(tuple(x) for x in shades)
                and frame.attributes==tuple(tuple(x) for x in attributes)
                and phase in (None,frame.phase) and frame.parent==parent):
                return prior
            raise ValueError('occurrence identity reused for different event')
        self._event_serial+=1
        row=EventHypothesis(identity,str(operator),dict(roles),
            self._clock if time is None else int(time),end,Epistemic(epistemic),
            float(confidence),tuple(evidence),self._episode,tuple(causes),interpretation,
            tuple(dict.fromkeys(str(x) for x in missing_roles)),str(tense),
            tuple(dict.fromkeys(str(x) for x in aspect)))
        self.events.append(row)
        self._event_index[identity]=row
        self._group_index[row.operator].append(row)
        modality=Epistemic(epistemic)
        polarity=(-1 if modality==Epistemic.DENIED else 1) if polarity is None else int(polarity)
        resolved_phase=(phase or ('hypothetical' if modality==Epistemic.COUNTERFACTUAL else
                                  'intended' if modality==Epistemic.PREDICTED else
                                  'prevented' if modality in (Epistemic.DENIED,) else
                                  'actual'))
        frame=self.add_frame(operator,roles,time=row.start,end=row.end,
            phase=resolved_phase,modality=modality,
            polarity=polarity,
            confidence=confidence,evidence=evidence,identity='frame:'+identity,
            parent=parent,interpretation=interpretation,missing_roles=missing_roles,
            tense=tense,aspect=aspect,quantities=quantities,shades=shades,
            attributes=attributes)
        if evidence:
            for cause in causes:
                parent_id=('frame:'+cause if 'frame:'+cause in self.frames else cause)
                if parent_id in self.frames:
                    self.add_cause(parent_id,frame.identity,kind='physical',
                                   confidence=confidence,evidence=evidence)
        if (execute and polarity>0 and resolved_phase in ('completed','actual','result')
                and modality in _FACTUAL and tense!='future' and not row.missing_roles):
            self._apply_schemas(row)
        return row

    def add_goal(self,owner,constraints,*,status='active',parent=None,
                 confidence=1.,evidence=()):
        if owner not in self.entities and owner not in self.bindings:
            raise ValueError('goal owner must be an entity or binding')
        identity='g'+str(self._goal_serial); self._goal_serial+=1
        row=GoalHypothesis(identity,owner,tuple(tuple(x) for x in constraints),
                           str(status),parent,float(confidence),tuple(evidence),self.episode)
        self.goals[identity]=row
        return row

    def add_partial(self,concepts,*,source,time=None,tokens=(),confidence=1.,
                    status='unresolved'):
        values=tuple(dict.fromkeys(str(x) for x in concepts if str(x)))
        if not source or not values or not 0.<confidence<=1.:
            raise ValueError('invalid partial observation')
        identity='p'+str(self._partial_serial); self._partial_serial+=1
        structure=tuple((str(form),tuple(dict.fromkeys(str(x) for x in tags)))
                        for form,tags in tokens)
        row=PartialObservation(identity,self._episode,self._clock if time is None else int(time),
                               values,str(source),structure,float(confidence),str(status))
        self.partials[identity]=row
        return row

    def add_frame(self,predicate,roles,*,time=None,end=None,phase='actual',
                  modality=Epistemic.OBSERVED,polarity=1,confidence=1.,
                  evidence=(),identity=None,parent=None,interpretation=None,
                  missing_roles=(),tense='',aspect=(),quantities=(),shades=(),
                  attributes=()):
        """Commit one typed proposition without conflating phase and truth source."""
        allowed=_PHASES
        if (not predicate or not roles or phase not in allowed or polarity not in (-1,1)
                or not 0.<confidence<=1.):
            raise ValueError('invalid semantic frame')
        for _,value in dict(roles).items():
            if value not in self.entities and value not in self.bindings and value not in self.collections:
                raise ValueError('frame role must reference native identity')
        identity=identity or 'f'+str(self._frame_serial); self._frame_serial+=1
        row=SemanticFrame(identity,str(predicate),tuple(sorted(
            (str(k),str(v)) for k,v in dict(roles).items())),
            self._clock if time is None else int(time),end,str(phase),
            Epistemic(modality),int(polarity),float(confidence),tuple(evidence),
            self._episode,parent,interpretation,
            tuple(dict.fromkeys(str(x) for x in missing_roles)),str(tense),
            tuple(dict.fromkeys(str(x) for x in aspect)),
            tuple(tuple(x) for x in quantities),
            tuple(tuple(x) for x in shades),
            tuple(tuple(x) for x in attributes))
        self.frames[identity]=row
        return row

    @staticmethod
    def _frame_identity(value):
        value=str(value)
        return value if value.startswith('frame:') else 'frame:'+value

    def add_content(self,parent,child,*,owner='',mode='content',factuality='unresolved',
                    world='',control='',temporal='',surface='',confidence=1.,evidence=()):
        """Connect complete frames without asserting the child in this world."""
        parent=self._frame_identity(parent);child=self._frame_identity(child)
        allowed={'actual','scoped','nonactual','unresolved'}
        if (parent not in self.frames or child not in self.frames or parent==child or
                factuality not in allowed or not mode or not 0.<confidence<=1.):
            raise ValueError('invalid content link')
        if owner and owner not in self.entities and owner not in self.bindings and owner not in self.collections:
            raise ValueError('content owner must be a native identity')
        existing=next((row for row in self.content_links
                       if row.episode==self._episode and
                       (row.parent,row.child,row.owner,row.mode,row.factuality,row.world,
                        row.control,row.temporal,row.surface)==
                       (parent,child,str(owner),str(mode),str(factuality),str(world),
                        str(control),str(temporal),str(surface))),None)
        if existing:return existing
        identity='l'+str(self._content_serial);self._content_serial+=1
        row=ContentFrameLink(identity,parent,child,str(owner),str(mode),
            str(factuality),str(world),str(control),str(temporal),str(surface),
            float(confidence),tuple(evidence),self._episode)
        self.content_links.append(row)
        return row

    def add_aspect(self,operator,content,phase,*,controller='',confidence=1.,evidence=()):
        """Attach an aspectual phase to its controlled event frame."""
        operator=self._frame_identity(operator);content=self._frame_identity(content)
        if (operator not in self.frames or content not in self.frames or operator==content or
                not phase or not 0.<confidence<=1.):
            raise ValueError('invalid aspect link')
        if controller and controller not in self.entities and controller not in self.bindings and controller not in self.collections:
            raise ValueError('aspect controller must be a native identity')
        existing=next((row for row in self.aspects if row.episode==self._episode and
                       (row.operator,row.content,row.phase,row.controller)==
                       (operator,content,str(phase),str(controller))),None)
        if existing:return existing
        identity='a'+str(self._aspect_serial);self._aspect_serial+=1
        row=AspectLink(identity,operator,content,str(phase),str(controller),
                       float(confidence),tuple(evidence),self._episode)
        self.aspects.append(row)
        return row

    def new_inventory(self,item_kind,container,*,holder='',batch='',world='',
                      time=None,confidence=1.,evidence=()):
        """Return the stable ledger for an item kind inside one container.

        Holder is intentionally a state on the inventory rather than part of
        its identity, so transferring a basket does not replace its contents.
        """
        item_kind=str(item_kind);container=str(container)
        if (not item_kind or container not in self.entities and container not in self.bindings
                and container not in self.collections or not 0.<confidence<=1.):
            raise ValueError('invalid inventory')
        existing=next((row for row in self.inventories.values()
                       if row.episode==self._episode and
                       (row.item_kind,row.container,row.batch,row.world)==
                       (item_kind,container,str(batch),str(world))),None)
        if existing:
            identity=existing.identity
        else:
            identity=self.new_entity('inventory',('inventory',),evidence)
            row=InventoryFluent(identity,item_kind,container,str(batch),str(world),
                                float(confidence),tuple(evidence),self._episode)
            self.inventories[identity]=row
            self._inventory_serial+=1
            self.add_state('location',identity,container,time=time,
                           epistemic=Epistemic.INFERRED,confidence=confidence,
                           evidence=evidence)
        if holder:
            holder=str(holder)
            if holder not in self.entities and holder not in self.bindings and holder not in self.collections:
                raise ValueError('inventory holder must be a native identity')
            live=self.state('custody',identity,time=time)
            if not any(value==holder for value,_,_ in live):
                self.add_state('custody',identity,holder,time=time,
                               epistemic=Epistemic.INFERRED,confidence=confidence,
                               evidence=evidence)
        return identity

    def inventory(self,item_kind,*,container=None,holder=None,time=None):
        """Find compatible ledgers without conflating holder and container."""
        stamp=self._clock if time is None else int(time)
        rows=[]
        for row in self.inventories.values():
            if row.episode!=self._episode or row.item_kind!=str(item_kind):continue
            if container is not None and row.container!=container:continue
            if holder is not None:
                held={value for value,_,_ in self.state('custody',row.identity,time=stamp)}
                owned={value for value,_,_ in self.state('owner',row.identity,time=stamp)}
                if holder not in held|owned:continue
            rows.append(row)
        return tuple(sorted(rows,key=lambda row:(-row.confidence,row.identity)))

    def unresolved_role(self,plan):
        """Return evidence for an event whose requested role is explicitly open.

        Absence and ignorance are different. A passive occurrence can entail
        an actor role without naming its filler; this query keeps that gap
        unresolved instead of reporting that no such occurrence is known.
        """
        if not isinstance(plan,QueryPlan):return None
        descriptions={row[1]:row[2] for row in plan.constraints
                      if len(row)>=3 and row[0]=='denotes'}
        resolved={}
        for variable,label in descriptions.items():
            candidates=self.candidates(label)
            if len(candidates)==1:resolved[variable]=candidates[0][0]
        events={row[1]:(row[2] if len(row)>2 else '*')
                for row in plan.constraints if row and row[0]=='event'}
        for event_var,operator in events.items():
            wanted=next((row[2] for row in plan.constraints
                         if len(row)==4 and row[0]=='role' and row[1]==event_var
                         and row[3] in plan.select),None)
            if not wanted:continue
            fixed={}
            unresolved_reference=False
            for row in plan.constraints:
                if len(row)!=4 or row[0]!='role' or row[1]!=event_var or row[3] in plan.select:
                    continue
                value=row[3]
                if str(value).startswith('?'):
                    if value not in resolved:
                        unresolved_reference=True;break
                    value=resolved[value]
                fixed[row[2]]=value
            if unresolved_reference:continue
            for event in self.events:
                if event.episode!=self.episode or wanted not in event.missing_roles:continue
                if operator not in ('*',None,event.operator) and not str(operator).startswith('?'):
                    left=self.predicate_aliases.get(str(operator),str(operator))
                    right=self.predicate_aliases.get(event.operator,event.operator)
                    if left!=right:continue
                if any(event.roles.get(role)!=value for role,value in fixed.items()):continue
                return wanted,event.operator,event.evidence
        return None

    def add_cause(self,cause,effect,*,kind='physical',direction=1,
                  confidence=1.,evidence=(),identity=None):
        """Add a constrained dependency; adjacency is never sufficient evidence."""
        kinds={'physical','enable','prevent','motivate','purpose','evidence','result'}
        known=set(self.frames)|{x.identity for x in self.events}|set(self.goals)
        known.update(x.identity for x in self.numeric_transitions)
        if (cause not in known or effect not in known or cause==effect or kind not in kinds
                or direction not in (-1,1) or not 0.<confidence<=1. or not evidence):
            raise ValueError('invalid causal link')
        identity=identity or 'c'+str(self._cause_serial); self._cause_serial+=1
        row=CausalLink(identity,str(cause),str(effect),str(kind),int(direction),
                       float(confidence),tuple(evidence),self._episode)
        self.causes[identity]=row
        return row

    def add_conditional(self,antecedents,consequents,*,mode='when',
                        confidence=1.,evidence=(),identity=None):
        """Retain a conditional/habitual dependency without asserting it.

        Unlike a causal link, a conditional can describe preference, timing,
        permission or correlation.  Execution therefore requires an explicit
        matching antecedent and never follows from narrative adjacency.
        """
        antecedents=tuple(dict.fromkeys(str(x) for x in antecedents))
        consequents=tuple(dict.fromkeys(str(x) for x in consequents))
        if (not antecedents or not consequents or mode not in
                {'if','when','while','unless','habitual'} or
                any(x not in self.frames for x in (*antecedents,*consequents)) or
                not 0.<confidence<=1. or not evidence):
            raise ValueError('invalid conditional rule')
        identity=identity or 'u'+str(self._conditional_serial)
        self._conditional_serial+=1
        row=ConditionalRule(identity,antecedents,consequents,str(mode),
                            float(confidence),tuple(evidence),self._episode)
        self.conditionals[identity]=row
        return row

    def causal_paths(self,cause=None,effect=None,*,positive=True,max_depth=6):
        """Return provenance-preserving directed paths, including prevention sign."""
        outgoing=defaultdict(list)
        for row in self.causes.values(): outgoing[row.cause].append(row)
        starts=(cause,) if cause is not None else tuple(outgoing)
        found=[]; agenda=[(x,(),1,1.) for x in starts]
        while agenda:
            node,path,sign,mass=agenda.pop(0)
            if len(path)>=max_depth: continue
            for edge in outgoing.get(node,()):
                if any(old.identity==edge.identity for old in path): continue
                next_path=(*path,edge); next_sign=sign*edge.direction
                next_mass=mass*edge.confidence
                if (effect is None or edge.effect==effect) and (not positive or next_sign>0):
                    found.append((next_path,next_sign,next_mass))
                agenda.append((edge.effect,next_path,next_sign,next_mass))
        return tuple(sorted(found,key=lambda x:(-x[2],len(x[0]))))

    def _apply_numeric(self,transition,prior,*,close_prior=True):
        old=prior.value if prior else 0.
        op,x=transition.operator,transition.amount
        if op=='set':after=x
        elif op=='add':after=old+x
        elif op=='remove':after=old-x
        elif op=='multiply':after=old*x
        else:after=old/x
        transition=replace(transition,before=prior.value if prior else None,after=after)
        spread=transition.spread
        proof=transition.evidence
        exact=transition.exact and not spread
        if prior:
            if close_prior:
                prior.end=transition.time-1
            if op!='set':
                uncertainty=max(prior.value-prior.lower,prior.upper-prior.value)
                spread+=uncertainty*(abs(x) if op=='multiply' else 1/abs(x) if op=='divide' else 1.)
                exact=exact and prior.exact
                proof=tuple(dict.fromkeys(prior.evidence+proof))
        row=QuantityFluent(transition.qid,transition.subject,transition.dimension,after,
            after-spread,after+spread,transition.unit,transition.time,None,exact,
            transition.confidence,proof,transition.episode,
            transition.dependencies,transition.lineage,
            transition.event,transition.role)
        return row,transition

    def _quantities_from_deltas(self):
        latest={}; unconditional={}; self.quantities=[]
        indices=sorted(range(len(self.numeric_transitions)),key=lambda i:self.numeric_transitions[i].time)
        for i in indices:
            delta=self.numeric_transitions[i]
            if not delta.materialized:
                continue
            base=(delta.episode,delta.subject,delta.dimension,delta.unit)
            branch=tuple(delta.dependencies)
            key=(*base,branch)
            prior=latest.get(key) or unconditional.get(base)
            row,delta=self._apply_numeric(delta,prior,close_prior=not branch)
            self.quantities.append(row)
            self.numeric_transitions[i]=delta
            latest[key]=row
            if not branch:unconditional[base]=row
        # A complete set of mutually exclusive branches supersedes the
        # unconditional predecessor, while retaining one fluent per world.
        groups=defaultdict(list)
        for row in self.quantities:
            if len(row.dependencies)==1:
                groups[(row.episode,row.subject,row.dimension,row.unit,
                        row.start,row.dependencies[0][0])].append(row)
        for (episode,subject,dimension,unit,stamp,_),rows in groups.items():
            outcomes={r.dependencies[0][1] for r in rows}
            masses={r.dependencies[0][1]:dict(r.lineage).get(
                    ('outcome',r.dependencies[0][0]),0.) for r in rows}
            if len(outcomes)<2 or fsum(masses.values())<1.-EPSILON:continue
            prior=next((r for r in reversed(self.quantities)
                        if r.episode==episode and r.subject==subject and
                        r.dimension==dimension and r.unit==unit and
                        not r.dependencies and r.start<stamp),None)
            if prior:prior.end=stamp-1

    def add_quantity(self,subject,dimension,amount,*,unit='count',operation='set',
                     time=None,exact=True,uncertainty=0.,confidence=1.,evidence=(),
                     dependencies=(),lineage=(),event='',role=''):
        if subject not in self.entities and subject not in self.bindings and subject not in self.collections:
            raise ValueError('quantity subject must be native identity')
        if operation not in {'set','add','remove','multiply','divide'} or not dimension:
            raise ValueError('invalid numeric operation')
        stamp=self._clock if time is None else int(time); self._clock=max(self._clock,stamp)
        amount=float(amount)
        if operation=='divide' and not amount:raise ZeroDivisionError('quantity division by zero')
        qid='q'+str(self._quantity_serial); self._quantity_serial+=1
        tid='n'+str(self._numeric_serial); self._numeric_serial+=1
        delta=NumericTransition(tid,operation,subject,str(dimension),amount,str(unit),
            None,amount,stamp,float(confidence),tuple(evidence),self._episode,qid,
            abs(float(uncertainty)),bool(exact),True,
            tuple(dependencies),tuple(lineage),str(event),str(role))
        prior=next((x for x in reversed(self.quantities)
                    if x.subject==subject and x.dimension==str(dimension)
                    and x.unit==str(unit) and x.episode==self._episode),None)
        if prior and prior.start>stamp:
            self.numeric_transitions.append(delta);self._quantities_from_deltas()
            return next(x for x in self.quantities if x.identity==qid),self.numeric_transitions[-1]
        row,delta=self._apply_numeric(delta,prior,close_prior=not dependencies)
        self.numeric_transitions.append(delta); self.quantities.append(row)
        return row,delta

    def quantity(self,subject,dimension,*,unit=None,time=None,episodes=None):
        stamp=self._clock if time is None else int(time);self._clock=max(self._clock,stamp)
        subjects={x for x,_ in self.binding_options(subject)} or {subject}
        if episodes is None:episodes=(self._episode,)
        rows=[x for x in self.quantities if x.subject in subjects and
              x.dimension==str(dimension) and (unit is None or x.unit==str(unit)) and
              x.active(stamp) and (episodes is None or x.episode in episodes)]
        total=fsum(x.confidence for x in rows)
        return tuple((x,x.confidence/total) for x in sorted(
            rows,key=lambda x:(-x.confidence,-x.start))) if total else ()

    def new_collection(self,members,*,label=None,mode='collective',closed=True,
                       confidence=1.,evidence=()):
        if mode not in {'collective','distributive','sequence','alternative'}:
            raise ValueError('unknown collection mode')
        raw=(members if isinstance(members,dict) else
             {x[0]:x[1] for x in members} if all(isinstance(x,(tuple,list)) and len(x)==2
                                                   for x in members) else
             {x:1. for x in members})
        if not raw or any(x not in self.entities and x not in self.bindings for x in raw):
            raise ValueError('collection needs native members')
        rows=tuple(sorted((str(x),float(p)) for x,p in raw.items() if p>0.))
        signature=tuple(x for x,_ in rows)
        existing=next((item for item in self.collections.values()
                       if item.episode==self._episode and item.mode==mode and
                       item.closed==bool(closed) and
                       tuple(x for x,_ in item.members)==signature),None)
        if existing:
            if label:self.alias(existing.identity,label,evidence=evidence)
            return existing.identity
        identity=self.new_entity(label or 'group',('collective','plural'),evidence)
        item=CollectionHypothesis(identity,rows,str(mode),bool(closed),
                                  float(confidence),tuple(evidence),self._episode)
        self.collections[identity]=item
        return identity

    def add_perspective(self,group,member,*,mode='collective',confidence=1.,evidence=()):
        if (group not in self.collections or
                member not in self.entities and member not in self.bindings or
                mode not in {'collective','distributive','sequence','alternative'} or
                not 0.<confidence<=1.):
            raise ValueError('invalid perspective link')
        collection=self.collections[group]
        if member not in dict(collection.members):
            raise ValueError('perspective member is outside the collection')
        existing=next((x for x in self.perspectives if x.episode==self._episode and
                       (x.group,x.member,x.mode)==(group,member,mode)),None)
        if existing:return existing
        identity='v'+str(self._perspective_serial);self._perspective_serial+=1
        row=PerspectiveLink(identity,group,member,str(mode),float(confidence),
                            tuple(evidence),self._episode)
        self.perspectives.append(row)
        return row

    def add_path_step(self,event,mover,place,stage,index,*,qualifier='',confidence=1.,evidence=()):
        if (event not in self.frames and event not in self._event_index or
                mover not in self.entities and mover not in self.bindings or
                place not in self.entities and place not in self.bindings or
                stage not in {'origin','waypoint','destination'} or
                not isinstance(index,int) or index<0 or not 0.<confidence<=1.):
            raise ValueError('invalid path step')
        existing=next((x for x in self.paths if x.episode==self._episode and
                       (x.event,x.mover,x.place,x.stage,x.index,x.qualifier)==
                       (event,mover,place,stage,index,str(qualifier))),None)
        if existing:return existing
        identity='h'+str(self._path_serial);self._path_serial+=1
        row=PathStep(identity,event,mover,place,str(stage),int(index),
                     float(confidence),tuple(evidence),self._episode,str(qualifier))
        self.paths.append(row)
        return row

    def route(self,event):
        wanted=str(event).removeprefix('frame:')
        return tuple(sorted((x for x in self.paths if x.episode==self._episode and
                            x.event.removeprefix('frame:')==wanted),
                            key=lambda x:(x.index,x.stage,x.identity)))

    def add_ordinal(self,subject,index,scope,role,*,relation='sequence',event='',
                    confidence=1.,evidence=()):
        if (subject not in self.entities and subject not in self.bindings or
                not isinstance(index,int) or not scope or not role or
                not relation or not 0.<confidence<=1.):
            raise ValueError('invalid ordinal constraint')
        existing=next((x for x in self.ordinals if x.episode==self._episode and
                       (x.subject,x.index,x.scope,x.role,x.relation,x.event)==
                       (subject,index,str(scope),str(role),str(relation),str(event))),None)
        if existing:return existing
        identity='o'+str(self._ordinal_serial);self._ordinal_serial+=1
        row=OrdinalConstraint(identity,subject,int(index),str(scope),str(role),
                              str(relation),str(event),float(confidence),tuple(evidence),self._episode)
        self.ordinals.append(row)
        return row

    def add_quantity_delta(self,subject,dimension,amount,*,unit='count',operation='add',
                           time=None,confidence=1.,evidence=(),dependencies=(),lineage=(),
                           event='',role=''):
        """Record a numeric change while refusing to invent an unknown basis.

        A known prior is updated normally.  Without one, the executable delta
        remains available as evidence but no exact total is materialized.
        """
        if operation not in {'add','remove','multiply','divide'}:
            raise ValueError('quantity delta requires a change operation')
        prior=next((x for x in reversed(self.quantities) if x.subject==subject and
                    x.dimension==str(dimension) and x.unit==str(unit) and
                    x.episode==self._episode),None)
        if prior:
            return self.add_quantity(subject,dimension,amount,unit=unit,
                operation=operation,time=time,confidence=confidence,evidence=evidence,
                dependencies=dependencies,lineage=lineage,event=event,role=role)[1]
        if subject not in self.entities and subject not in self.bindings and subject not in self.collections:
            raise ValueError('quantity subject must be native identity')
        amount=float(amount)
        if operation=='divide' and not amount:raise ZeroDivisionError('quantity division by zero')
        stamp=self._clock if time is None else int(time)
        identity='n'+str(self._numeric_serial);self._numeric_serial+=1
        row=NumericTransition(identity,operation,subject,str(dimension),amount,str(unit),
                              None,amount,stamp,float(confidence),tuple(evidence),
                              self._episode,None,0.,False,False,
                              tuple(dependencies),tuple(lineage),str(event),str(role))
        self.numeric_transitions.append(row)
        return row

    def add_quantity_alternatives(self,choices,dimension,amount,*,unit='count',
                                  operation='add',choice='identity',time=None,
                                  confidence=1.,evidence=(),event='',role=''):
        """Execute a quantity change in every live identity world.

        ``choices`` is a probability distribution over the participant that
        receives the operation.  For a participant with a known balance, each
        other world gets an explicit carry-forward fluent.  This preserves the
        unchanged consequence instead of collapsing a probabilistic reference
        into either a hard update or an unusable mention-local delta.
        """
        if operation not in {'set','add','remove','multiply','divide'}:
            raise ValueError('invalid alternative quantity operation')
        raw=[(str(subject),float(p)) for subject,p in choices if float(p)>0.]
        total=fsum(p for _,p in raw)
        if not raw or total<=0.:raise ValueError('quantity alternatives need probability mass')
        options=tuple((subject,p/total) for subject,p in raw)
        if any(subject not in self.entities and subject not in self.bindings and
               subject not in self.collections for subject,_ in options):
            raise ValueError('quantity alternative must be a native identity')
        stamp=self._clock if time is None else int(time);self._clock=max(self._clock,stamp)
        amount=float(amount);choice=str(choice)
        if operation=='divide' and not amount:raise ZeroDivisionError('quantity division by zero')
        before=list(self.quantities)
        for subject,_ in options:
            priors=[row for row in before if row.episode==self._episode and
                    row.subject==subject and row.dimension==str(dimension) and
                    row.unit==str(unit) and row.active(stamp)]
            # A previously unresolved opening balance stays unresolved.  The
            # delta remains executable evidence in its own identity branch.
            if not priors:
                for outcome,(selected,mass) in enumerate(options):
                    if selected!=subject:continue
                    deps=((choice,outcome),)
                    lineage=((('outcome',choice),mass*float(confidence)),)
                    if operation=='set':
                        self.add_quantity(subject,dimension,amount,unit=unit,
                            operation='set',time=stamp,confidence=mass*float(confidence),
                            evidence=evidence,dependencies=deps,lineage=lineage,
                            event=event,role=role)
                    else:
                        self.add_quantity_delta(subject,dimension,amount,unit=unit,
                            operation=operation,time=stamp,
                            confidence=mass*float(confidence),evidence=evidence,
                            dependencies=deps,lineage=lineage,event=event,role=role)
                continue
            # The common case is a deterministic history followed by one open
            # reference.  Preserve all active prior worlds independently.
            for prior in priors:
                for outcome,(selected,mass) in enumerate(options):
                    deps=tuple(dict.fromkeys((*prior.dependencies,(choice,outcome))))
                    lineage=dict(prior.lineage)
                    lineage[('outcome',choice)]=mass*float(confidence)
                    actual=selected==subject
                    op=operation if actual else 'set'
                    value=amount if actual else prior.value
                    qid='q'+str(self._quantity_serial);self._quantity_serial+=1
                    tid='n'+str(self._numeric_serial);self._numeric_serial+=1
                    self.numeric_transitions.append(NumericTransition(
                        tid,op,subject,str(dimension),value,str(unit),None,value,
                        stamp,mass*float(confidence),tuple(evidence),self._episode,
                        qid,0.,prior.exact,True,deps,tuple(lineage.items()),
                        str(event),str(role)))
        self._quantities_from_deltas()
        return tuple(row for row in self.quantities if row.start==stamp and
                     row.dimension==str(dimension) and row.unit==str(unit) and
                     any(row.subject==subject for subject,_ in options))

    def execute_projection(self,projection,*,evidence=(),time=None,derived_from=None,
                           epistemic=Epistemic.INFERRED):
        """Execute one complete compositional projection into native stores.

        Incomplete projections remain in ``schema_projections`` with their
        probability and residual mass.  This method never guesses a missing
        participant merely to make a schema executable.
        """
        from .schema_algebra import SchemaProjection
        if not isinstance(projection,SchemaProjection):
            raise TypeError('expected SchemaProjection')
        if projection not in self.schema_projections:self.schema_projections.append(projection)
        if projection.missing or projection.probability<=0.:return None
        proof=tuple(dict.fromkeys((*tuple(evidence),*(Evidence(
            source,'schema_projection',projection.probability,
            tuple(projection.occurrences)) for source in projection.sources))))
        confidence=max(EPSILON,min(1.,projection.probability))
        family=projection.family;args=projection.arguments
        if family in ('attribute','result'):
            if len(args)!=2:return None
            return self.add_state(str(projection.predicate),args[0],args[1],time=time,
                epistemic=epistemic,confidence=confidence,evidence=proof,
                derived_from=derived_from,polarity=projection.polarity)
        if family=='cause':
            if len(args)!=2:return None
            return self.add_cause(args[0],args[1],kind=str(projection.predicate),
                direction=projection.polarity,confidence=confidence,evidence=proof)
        if family=='intention':
            if len(args)!=2:return None
            owner,target=args
            frame=self.frames.get(str(target))
            if frame is None:return None
            constraints=(('frame',str(target),frame.predicate),)
            return self.add_goal(owner,constraints,status=str(projection.predicate),
                parent=derived_from,confidence=confidence,evidence=proof)
        if family=='perspective':
            if len(args)!=2:return None
            return self.add_perspective(args[0],args[1],mode=str(projection.predicate),
                confidence=confidence,evidence=proof)
        if family=='path':
            if len(args) not in (4,5):return None
            qualifier=str(args[4]) if len(args)==5 else ''
            row=self.add_path_step(args[0],args[1],args[2],str(projection.predicate),
                int(args[3]),qualifier=qualifier,
                confidence=confidence,evidence=proof)
            if (str(projection.predicate)=='destination' and not any(
                    state.relation=='location' and state.subject==args[1] and
                    state.value==str(args[2]) and state.active(self._clock)
                    for state in self._state_index.get(('location',args[1]),()))):
                self.add_state('location',args[1],args[2],time=time,
                    epistemic=epistemic,confidence=confidence,evidence=proof,
                    derived_from=derived_from)
            return row
        if family=='quantity':
            if len(args)!=4:return None
            return self.add_quantity_delta(args[0],str(args[1]),float(args[2]),unit=str(args[3]),
                operation=str(projection.predicate),time=time,confidence=confidence,evidence=proof)
        if family=='ordinal':
            if len(args) not in (4,5):return None
            return self.add_ordinal(args[0],int(args[1]),args[2],args[3],
                relation=str(projection.predicate),event=args[4] if len(args)>4 else '',
                confidence=confidence,evidence=proof)
        raise ValueError('unknown projection family')

    def reconstruct(self,uid,units=None):
        """Recover anchored arguments of a source occurrence from live memory."""
        from .reconstruction import project
        rid=uid.split('.')[0]
        if uid not in self.readings:
            if uid not in self.accounts.get(rid,{}).get('claims',{}):return None
            outcome=dict(complete=False,missing=('@anchor',),recovered=(),unaligned=())
        else:
            outcome=project(self,uid,self.readings[uid]['units'] if units is None else units)
        if rid in self.accounts:
            from .obligations import reverse
            outcome.update(reverse(self,self.accounts[rid],uid))
            outcome['bindings_intact']=self.check_account(rid,uid)
            outcome['complete']=outcome['complete'] and outcome['bindings_intact']
        return outcome

    def check_account(self,rid,uid=None,text=None):
        from .obligations import intact,seal,valid_source,reverse
        b=self.accounts.get(rid)
        if b is None or self.account_seals.get(rid)!=seal(b):return False
        if not valid_source(b,text if text is not None else b['text']):return False
        if uid is not None and uid not in b['claims']:return False
        for dep in b['references']:
            if uid and dep['uid']!=uid:continue
            for parent in dep['parents']:
                event=self._event_index.get(parent)
                if not event or dep['entity'] not in event.roles.values():return False
        return all(intact(self,x,b['claims'][x]) and not reverse(self,b,x)['broken']
                   for x in ([uid] if uid else b['claims']))

    def account(self,rid):
        # report() is read-only over the sealed account (it copies unit
        # rows and derives counts); every caller treats the result as
        # read-only evidence, so no defensive deepcopy is needed here.
        from .obligations import report
        data=report(self.accounts[rid])
        data['intact']=self.check_account(rid)
        data['targets_complete'] &= data['intact']
        return data

    def collection_members(self,identity,*,minimum=0.):
        row=self.collections.get(identity)
        return () if row is None else tuple((x,p) for x,p in row.members if p>=minimum)

    def maximal_collections(self,identities):
        """Return collection candidates not strictly contained by another.

        This is a native set operation used for plural discourse continuity.
        It preserves unrelated alternatives while allowing a previously
        introduced whole group to subsume member subgroups mentioned during a
        distributive clause.
        """
        rows=[]
        for identity in dict.fromkeys(identities):
            if identity not in self.collections:continue
            members=frozenset(x for x,p in self.collection_members(identity)
                              if p>0.)
            if members:rows.append((identity,members))
        return tuple(identity for identity,members in rows
                     if not any(members<other for _,other in rows))

    def teach_role(self,predicate,role,types,*,direction='any',source,success=True):
        if direction not in {'before','after','any'} or not predicate or not role or not source:
            raise ValueError('invalid role constraint')
        key=str(predicate),str(role); old=self.role_constraints.get(key)
        merged=dict(old.types if old else ())
        for kind,weight in dict(types).items():
            merged[str(kind)]=max(merged.get(str(kind),0.),float(weight))
        row=RoleConstraint(str(predicate),str(role),tuple(sorted(merged.items())),
            direction,(old.successes if old else 1.)+float(bool(success)),
            (old.failures if old else 1.)+float(not success),
            tuple(dict.fromkeys((*(old.sources if old else ()),str(source)))))
        self.role_constraints[key]=row
        self._lessons.append(('role',str(source),(str(predicate),str(role),tuple(dict(types).items()),direction,bool(success))))
        return row

    def role_compatibility(self,predicate,role,identity):
        schema=self.role_constraints.get((str(predicate),str(role)))
        if schema is None: return .5
        values=self.binding_options(identity) or ((identity,1.),)
        scores=[]
        for entity,mass in values:
            kinds=self.entities.get(entity,EntityHypothesis(entity)).types
            fit=max((kinds.get(kind,0.)*weight for kind,weight in schema.types),default=0.)
            scores.append(mass*fit)
        reliability=schema.successes/(schema.successes+schema.failures)
        return fsum(scores)*reliability

    def add_boundary(self,kind,cues=(),*,time=None,confidence=1.,evidence=()):
        if kind not in {'start','end','setting','goal','outcome','participant'}:
            raise ValueError('unknown event boundary')
        identity='b'+str(self._boundary_serial); self._boundary_serial+=1
        row=EventBoundary(identity,self._episode,
            self._clock if time is None else int(time),str(kind),
            tuple(dict.fromkeys(str(x) for x in cues)),float(confidence),tuple(evidence))
        self.boundaries.append(row); return row

    def goal_status(self,identity,status,source):
        row=self.goals[identity]
        self._goal_revisions.append((identity,source,row.status,str(status)))
        self.goals[identity]=replace(row,status=str(status),
            evidence=(*row.evidence,Evidence(source,'goal_update')))
        return self.goals[identity]

    def reconcile(self,operator,domains,*,time=None,separate=()):
        """Compare all role bindings before committing. No world writes."""
        from .joint import reconstruct,signed
        from functools import lru_cache
        policies=[(s.role_names,s.preconditions,
                   tuple(Evidence(src,'schema',1.,(s.name,)) for src in s.sources))
                  for s in self.schemas.values() if s.operator==operator]
        @lru_cache(None)
        def fact(rel,x,y):
            signs={1:set(),-1:set()};proof=[]
            functional=self.relation_schema(rel).functional
            for sign in signs:
                modes=_FACTUAL if sign>0 else _FACTUAL|{Epistemic.DENIED}
                for value,_,row in self.state(rel,x,time=time,polarity=sign,epistemic=modes):
                    if row.interpretation or row.outcome is not None or row.dependencies:continue
                    if functional or value==y:
                        signs[sign].add(value)
                        proof.extend(row.evidence)
            return signed(y,signs[1],signs[-1],functional),tuple(proof)
        options={}
        for field,choices in domains.items():
            options[field]=[]
            for opt in choices:
                schema=self.role_constraints.get((operator,opt.port))
                if schema and opt.identity in self.entities and self.entities[opt.identity].types:
                    if self.role_compatibility(operator,opt.port,opt.identity)>0:
                        opt=replace(opt,support=opt.support|{'type'})
                options[field].append(opt)
        return reconstruct(options,policies=policies,fact=fact,separate=separate,limit=self.beam)

    def propose_event(self,operator,role_options,*,evidence=(),commit=False,
                      epistemic=Epistemic.UNRESOLVED):
        """Jointly rank role and identity assignments for one event.

        ``role_options`` maps each semantic role to either one entity or a
        probability mapping.  Beam pruning occurs between roles; unresolved
        assignments remain explicit and are committed only by request.
        """
        from .joint import consensus,Option,frontier
        domains={}
        hypotheses=[({},0.)]
        for role,options in role_options.items():
            if isinstance(options,str):
                options={options:1.}
            if not options or any((x not in self.entities and x not in self.bindings) or p<=0.
                                  for x,p in options.items()):
                raise ValueError('invalid role alternatives')
            domains[role]=[Option(role,identity) for identity in options]
            expanded=[]
            for assignment,score in hypotheses:
                for identity,probability in options.items():
                    row=dict(assignment); row[str(role)]=identity
                    expanded.append((row,score+log(probability)))
            hypotheses=sorted(expanded,key=lambda row:-row[1])[:self.beam]
        checked=self.reconcile(operator,domains)
        status=defaultdict(set)
        for r in checked:status[r.assignments].add(r.status)
        scored=[]
        for roles,score in hypotheses:
            if status[tuple(sorted(roles.items()))]=={'opposed'}:score+=log(EPSILON)
            scored.append((roles,score))
        scored.sort(key=lambda r:-r[1])
        masses=_softmax((i,score) for i,(_,score) in enumerate(scored))
        out=tuple(MeaningHypothesis(str(operator),tuple(sorted(scored[i][0].items())),mass,
                                    tuple(evidence)) for i,mass in masses)
        if commit and out:
            agreed=consensus(checked)
            top=next((h for h in out if h.roles==agreed),None)
            if top:
                proof=tuple(dict.fromkeys((*evidence,*(e for r in frontier(checked) for e in r.evidence))))
                self.add_event(operator,dict(top.roles),epistemic=epistemic,
                               confidence=top.probability,evidence=proof)
        return out

    @staticmethod
    def _term(term,roles):
        return roles.get(term,term)

    def teach_schema(self,name,operator,roles,preconditions=(),effects=(),*,source,
                     confidence=1.,phase='outcome',duration=None,goal_effects=(),
                     alternatives=()):
        if not source or not operator or (not effects and not alternatives and not goal_effects):
            raise ValueError('schema requires source, operator and effect')
        old=self.schemas.get(name)
        sources=tuple(dict.fromkeys((*(old.sources if old else ()),source)))
        self.schemas[name]=TransitionSchema(name,operator,tuple(roles),
            tuple(tuple(x) for x in preconditions),tuple(tuple(x) for x in effects),
            float(confidence),sources,str(phase),None if duration is None else int(duration),
            tuple(tuple(x) for x in goal_effects),
            tuple((float(p),tuple(tuple(x) for x in rows)) for p,rows in alternatives))
        self._lessons.append(('schema',str(source),replace(self.schemas[name],sources=(str(source),))))
        return self.schemas[name]

    def observe_operator(self,form,roles,effects=(),*,source,evidence=()):
        """Update executable meanings for an unfamiliar operation.

        Argument structure filters impossible schemas. Observed consequences
        update the surviving alternatives. The surface form remains an
        explicit unresolved candidate, so a small schema inventory cannot
        turn one compatible exposure into false certainty.
        """
        if not form or not source or not roles:
            raise ValueError('operator observation requires form, roles and source')
        roles=dict(roles)
        effects={tuple(x) for x in effects}
        compatible=[]
        for schema in self.schemas.values():
            if not set(schema.role_names)<=set(roles):
                continue
            expected={(relation,self._term(subject,roles),self._term(value,roles))
                      for relation,subject,value in schema.effects}
            hits=len(expected & effects)
            conflicts=sum(1 for relation,subject,value in expected
                          if any(r==relation and s==subject and v!=value
                                 for r,s,v in effects))
            likelihood=(.05 if conflicts else .9 if hits else
                        .1 if effects else .5)
            compatible.append((schema.operator,likelihood))
        prior=self.operator_alternatives.get(form)
        factors={form:.1 if effects else .5}
        for name,likelihood in compatible:
            factors[name]=max(factors.get(name,0.),likelihood)
        updates=tuple(x for x in (prior.updates if prior else ()) if x[0]!=source)
        updates=(*updates,(source,tuple(sorted(factors.items()))))
        candidates=self._operator_posterior(form,updates)
        ev=tuple(dict.fromkeys((*tuple(evidence),Evidence(
            source,'operator_observation',1.,tuple(sorted(effects))))))
        old_evidence=prior.evidence if prior else ()
        row=OperatorAlternative(form,candidates,
            len(updates),tuple(dict.fromkeys((*old_evidence,*ev))),updates)
        self.operator_alternatives[form]=row
        before=prior.candidates if prior else ((form,1.),)
        self.lexicon[form]=candidates
        self.learning.transact(source,before,tuple(sorted(effects)),candidates,
                               (('lexeme:'+form,1.),('schema',.5)))
        self.learning.observe(LearningSignal(
            source,'operator_grounding',prediction=before,
            observation=tuple(sorted(effects)),context=(('form',form),)))
        return row

    def _operator_posterior(self,form,updates):
        names={form}
        for _,factors in updates:
            names.update(name for name,_ in factors)
        scores={name:0. for name in sorted(names)}
        for _,raw in updates:
            factors=dict(raw)
            fallback=factors.get(form,.5)
            for name in names:
                scores[name]+=log(max(EPSILON,factors.get(name,fallback)))
        return tuple(sorted(_softmax(scores.items()),key=lambda row:(-row[1],row[0])))

    def operator_meanings(self,form):
        if form in self.lexicon:
            return self.lexicon[form]
        if form in self.operator_alternatives:
            return self.operator_alternatives[form].candidates
        return ((form,1.),)

    def learn_lexeme(self,form,candidates,*,source,observation=()):
        """Update a graded form-to-concept mapping without a hard alias cutover."""
        if not form or not source:
            raise ValueError('lexeme learning needs form and source')
        prior=self.operator_meanings(form)
        likelihoods=dict(candidates)
        names=set(dict(prior))|set(likelihoods)|{str(form)}
        base=dict(prior)
        scores={name:log(max(EPSILON,base.get(name,EPSILON)))+
                     log(max(EPSILON,float(likelihoods.get(name,.5)))) for name in names}
        posterior=tuple(sorted(_softmax(scores.items()),key=lambda row:(-row[1],row[0])))
        self._lessons.append(('lexeme',str(source),(form,tuple(likelihoods.items()),tuple(observation))))
        self.lexicon[str(form)]=posterior
        self.learning.transact(source,prior,tuple(observation),posterior,
                               (('lexeme:'+str(form),1.),))
        return posterior

    def operator_aliases(self,minimum=.75):
        """Expose only uniquely grounded transfers to a language adapter."""
        out={}
        forms=set(self.operator_alternatives)|set(self.lexicon)
        for form in forms:
            candidates=self.operator_meanings(form)
            if not candidates:
                continue
            meaning,probability=candidates[0]
            rival=candidates[1][1] if len(candidates)>1 else 0.
            if meaning!=form and probability>=minimum and probability>rival:
                out[form]=meaning
        return out

    def _observation_weights(self,row):
        """Primitive factors, shared by a report and everything it entails."""
        if getattr(row,'lineage',()):
            return dict(row.lineage)
        weight=getattr(row,'confidence',1.)
        context=self.interpretations.get(getattr(row,'interpretation',None))
        if context and 0.<weight<=context.probability:
            # The World adapter includes its prior in every claim. Keep that
            # prior in the solver's branch factor, never in each observation.
            weight/=context.probability
        if weight==1.:return {}
        if getattr(row,'evidence',()):
            detail=tuple(sorted({(e.source,e.channel,e.detail) for e in row.evidence},key=repr))
            key=('observation',detail)
        elif isinstance(row,StateFluent):
            key=('fluent',row.episode,row.relation,row.subject,row.value,row.start)
        else:
            key=('claim',getattr(row,'identity',str(row)).removeprefix('frame:'))
        return {key:weight}

    def _premises(self,event,schema):
        # Keep independent derivations. If multiple premises depend on a
        # stochastic effect, they must all name the same outcome of that event.
        paths=[({}, {}, ())]
        for relation,subject,value in schema.preconditions:
            s=self._term(subject,event.roles); v=self._term(value,event.roles)
            candidates=[x for x in self._state_index.get((relation,s),())
                        if x.episode==event.episode and x.active(event.start)
                        and x.polarity>0 and x.epistemic in _FACTUAL and x.interpretation in (None,event.interpretation)
                        and not self._opposed(x,event.start)]
            functional=self.relation_schema(relation).functional
            expanded=[]
            for row in candidates:
                if row.value!=v:continue
                if functional and any(x.value!=v and (not x.dependencies or
                        x.dependencies==row.dependencies) for x in candidates):continue
                for deps,weights,proof in paths:
                    if any(k in deps and deps[k]!=v for k,v in row.dependencies):continue
                    shared=weights.copy()
                    for key,p in self._observation_weights(row).items():
                        shared[key]=min(shared.get(key,1.),p)
                    expanded.append((deps|dict(row.dependencies),shared,
                                     tuple(dict.fromkeys(proof+row.evidence))))
            if not expanded:return ()
            paths=expanded
        return paths

    def _apply_schemas(self,event):
        viable=[]
        for schema in self.schemas.values():
            if schema.operator!=event.operator or not set(schema.role_names)<=set(event.roles):
                continue
            paths=self._premises(event,schema)
            if not paths:continue
            for p,effects in schema.alternatives or ((1.,schema.effects),):
                viable.append((schema,float(p),effects,paths))
        total=fsum(schema.confidence*p for schema,p,_,_ in viable)
        if total<=0.:return
        context=self.interpretations.get(event.interpretation)
        for outcome,(schema,p,effects,paths) in enumerate(viable):
            mass=schema.confidence*p/total
            if mass<=0.:continue
            effect_time=(event.end if schema.phase=='outcome' and event.end is not None
                         else event.start+(schema.duration or 0))
            for deps,weights,premises in paths:
                proof=tuple(dict.fromkeys((*event.evidence,*premises,
                    Evidence(schema.sources[-1],'schema',mass,(schema.name,)))))
                lineage=weights.copy()
                for key,weight in self._observation_weights(event).items():
                    lineage[key]=min(lineage.get(key,1.),weight)
                if len(viable)>1:
                    deps=deps|{event.identity:outcome}
                    lineage['outcome',event.identity]=mass
                confidence=prod(lineage.values())*(context.probability if context else 1.)
                if not confidence:continue
                for relation,subject,value in effects:
                    s=self._term(subject,event.roles); v=self._term(value,event.roles)
                    self.add_state(relation,s,v,time=effect_time,
                        epistemic=Epistemic.INFERRED,confidence=confidence,evidence=proof,
                        interpretation=event.interpretation,derived_from=event.identity,
                        outcome=outcome if len(viable)>1 else None,
                        dependencies=tuple(sorted(deps.items())),lineage=tuple(lineage.items()))
                if deps:continue
                for raw in schema.goal_effects:
                    owner=self._term(raw[0],event.roles)
                    constraints=tuple(tuple(self._term(x,event.roles) for x in item)
                                      for item in raw[1:])
                    goal=self.add_goal(owner,constraints,confidence=confidence,evidence=proof)
                    self._derived_goals[goal.identity]=event.identity

    def add_temporal(self,left,relation,right,confidence=1.,evidence=()):
        if relation not in {'before','after','during','overlaps','starts','ends','equals'}:
            raise ValueError('unknown temporal relation')
        row=TemporalConstraint(left,relation,right,float(confidence),tuple(evidence),self.episode)
        self.temporal.append(row); return row

    def order(self,values,relation='before'):
        graph=defaultdict(set)
        for row in self.temporal:
            if row.episode!=self.episode:continue
            if row.relation=='before': graph[row.left].add(row.right)
            elif row.relation=='after': graph[row.right].add(row.left)
        def precedes(a,b):
            seen=set(); agenda=[a]
            while agenda:
                x=agenda.pop()
                if x==b: return True
                if x not in seen:
                    seen.add(x); agenda.extend(graph[x])
            return False
        return tuple(sorted(values,key=lambda x:sum(precedes(y,x) for y in values)))

    def extrema(self,relation,subjects,mode='max',time=None):
        rows=[]
        for subject in subjects:
            values=self.state(relation,subject,time=time)
            if not values:
                continue
            try: value=float(values[0][0])
            except (TypeError,ValueError): continue
            rows.append((value,subject))
        if not rows:
            return ()
        target=(max if mode=='max' else min)(v for v,_ in rows)
        return tuple(s for v,s in rows if v==target)

    def equal_by(self,relation,left,right,time=None):
        a={v for v,_,_ in self.state(relation,left,time=time)}
        b={v for v,_,_ in self.state(relation,right,time=time)}
        return bool(a and a&b)

    def classify(self,relation,subject,value,time=None):
        stamp=self.now if time is None else int(time)
        positive=self.state(relation,subject,time=stamp,epistemic=_FACTUAL,polarity=1)
        denied=self.state(relation,subject,time=stamp,epistemic=tuple(Epistemic),polarity=-1)
        pos=[r for v,_,r in positive if v==value]
        neg=[r for v,_,r in denied if v==value]
        if any(e.channel=='simulation' for r in neg for e in r.evidence):return 'contradicted'
        if pos and neg:return 'disputed'
        if neg:return 'contradicted'
        if pos:
            if all(r.dependencies or r.outcome is not None for r in pos):return 'unresolved'
            if self.relation_schema(relation).functional and any(v!=value for v,_,_ in positive):
                return 'disputed'
            return 'supported'
        if any(v==value for v,_,_ in self.state(relation,subject,time=stamp,
                epistemic=(Epistemic.UNRESOLVED,))):return 'unresolved'
        return 'unknown'

    @staticmethod
    def partitive(items,index):
        if not items:
            return None
        return tuple(items)[index]

    def partial_bindings(self,plan):
        """Retain supported variable assignments and explicit open obligations."""
        from .open_model import probe
        return probe(self,plan)

    def solve(self,plan):
        """Evaluate typed, episode-local conjunctions without beam-cutting facts."""
        from .logic import execute
        return execute(self,plan)

    def solve_partial(self,plan):
        """Evaluate hard terms, then soft terms three-valued with coverage.

        Planning always succeeds when a hard-grounded reading exists;
        soft terms report satisfied/violated/unknown instead of
        emptying the result set.  Warrant (supported vs hypothesis)
        is decided by consumers from the coverage record."""
        from .logic import execute
        return execute(self,plan,partial=True)

    def evaluate_claim(self,plan,expected):
        if isinstance(plan,dict):
            plan=QueryPlan(tuple(plan.get('select',())),tuple(plan.get('constraints',())),
                           plan.get('aggregation'),plan.get('answer_shape','scalar'),plan.get('max_assignments',65536))
        if (isinstance(plan,QueryPlan) and len(plan.constraints)==1 and not plan.aggregation
                and len(plan.select)==1 and len(plan.constraints[0]) in (4,5)
                and plan.constraints[0][0]=='state' and plan.constraints[0][3]==plan.select[0]):
            _,rel,subject,_,*times=plan.constraints[0]
            if subject in self.entities and not str(rel).startswith('?') and rel not in (None,'*'):
                when=times[0] if times else self.now
                status=self.classify(rel,subject,expected,when)
                if status in ('disputed','contradicted','unresolved'):
                    claims=self.state(rel,subject,time=when,epistemic=tuple(Epistemic))
                    proofs=tuple(r.evidence for v,_,r in claims if v==expected or status=='disputed')
                    return QueryResult(expected,status,0.,(),tuple(dict.fromkeys(
                        e for proof in proofs for e in proof)),proofs)
        rows=self.solve(plan)
        if rows and rows[0].truncated:return rows[0]
        supported=fsum(x.probability for x in rows if x.value==expected)
        if supported:
            return next(x for x in rows if x.value==expected)
        return QueryResult(expected,'unresolved' if rows else 'unknown',0.)

    def query(self,program):
        """Execute a typed native query without a language-specific fallback."""
        if isinstance(program,(QueryPlan,dict)):
            return self.solve(program)
        op,*args=program
        if op=='state':
            return self.state(*args)
        if op=='recall':
            return self.recall_state(*args)
        if op=='classify':
            return self.classify(*args)
        if op=='equal':
            return self.equal_by(*args)
        if op=='extrema':
            relation,subjects,*mode=args
            return self.extrema(relation,subjects,mode[0] if mode else 'max')
        if op=='order':
            return self.order(*args)
        if op=='partitive':
            return self.partitive(*args)
        if op=='quantity':
            return self.quantity(*args)
        if op=='causal_paths':
            return self.causal_paths(*args)
        if op=='members':
            return self.collection_members(*args)
        raise ValueError('unknown native query')

    def ingest_worlds(self,branches,source='language'):
        """Ingest every viable adapter world as a correlated interpretation."""
        branches=tuple(branches)
        if not branches:
            return ()
        weighted=[]
        for row in branches:
            if isinstance(row,tuple):
                world,score=row
            else:
                world,score=row.world,row.score
            weighted.append((world,float(score)))
        group=('world',self._episode,self._interpretation_serial)
        masses=_softmax((i,score) for i,(_,score) in enumerate(weighted))
        out=[]
        for index,mass in masses:
            world,_=weighted[index]
            identity='h'+str(self._interpretation_serial); self._interpretation_serial+=1
            self._world_groups[identity]=group
            self.interpretations[identity]=Interpretation(identity,mass)
            before_states=len(self.states); before_events=len(self.events)
            self.ingest_world(world,source,confidence=mass,interpretation=identity)
            assertions=tuple((x.relation,x.subject,x.value,x.start,x.epistemic.value)
                             for x in self.states[before_states:])
            events=tuple((x.identity,x.operator,tuple(sorted(x.roles.items())),x.start,
                          x.epistemic.value) for x in self.events[before_events:])
            item=Interpretation(identity,mass,modality=Epistemic.REPORTED,
                delta=WorldDelta(assertions,events,()),
                evidence=(Evidence(source,'language_hypothesis',mass),))
            self.interpretations[identity]=item
            out.append(item)
        return tuple(out)

    def ingest_world(self,world,source='language',*,confidence=1.,interpretation=None):
        """Project one adapter World into the canonical belief substrate.

        Text is testimony, never sensory observation. ``ingest_perception`` is
        the only adapter that creates OBSERVED assertions by default.
        """
        self._clock=max(self._clock,int(world.now))
        evidence_cache={}
        def proof(row,channel='language'):
            key=(tuple(row.support),channel)
            if key not in evidence_cache:
                origin=next((str(x) for x in row.support if str(x) and not str(x).startswith('@')),source)
                evidence_cache[key]=tuple(Evidence(label,channel,1.,tuple(row.support))
                                          for label in dict.fromkeys((source,origin)))
            return evidence_cache[key]
        def entity(x):
            if x in world.references and x not in world.bindings:
                options={}
                for y,p in world.references[x].options:
                    for candidate,mass in self.binding_options(entity(y)):
                        options[candidate]=options.get(candidate,0.)+float(p)*mass
                pair=(self._episode,str(x))
                if pair in self._episode_external:
                    return self._episode_external[pair]
                mention=self.mention(x,world.labels.get(x,x),tuple(options.items()),
                                     (('status','unresolved'),),
                                     (Evidence(source,'reference'),))
                self.open_identity(mention,dict(self.binding_options(mention)),
                                   (Evidence(source,'reference'),))
                return mention
            resolved=world.identity(x)[0] if x in world.bindings else x
            label=world.labels.get(resolved,world.labels.get(x,str(resolved)))
            pair=(self._episode,str(resolved))
            if pair in self._episode_external:
                return self._episode_external[pair]
            mention=self.mention(resolved,label,features=(('types','|'.join(world.traits.get(resolved,()))),),
                                 evidence=(Evidence(source,'mention'),))
            return mention
        for scope in world.history:
            live=tuple(world.live(scope))
            event_rows=defaultdict(dict)
            for row in live:
                signature=(self._episode,interpretation if confidence<1. else None,scope,row.time,row.positive,row.atom,row.support)
                if signature in self._seen:
                    continue
                self._seen.add(signature)
                if row.atom[0]=='ι' and len(row.atom)==4:
                    _,event,role,value=row.atom
                    event_rows[event][role]=(value,row)
                    continue
                relation,*args=row.atom
                if len(args)<2:
                    continue
                subject=entity(args[0]); value=entity(args[1]) if args[1] in world.labels or args[1] in world.references else str(args[1])
                epistemic=Epistemic.DENIED if not row.positive else Epistemic.REPORTED
                self.add_state(relation,subject,value,time=row.time,epistemic=epistemic,
                               confidence=confidence,
                               evidence=proof(row,'report' if scope else 'language'),
                               interpretation=interpretation)
            for event,edges in event_rows.items():
                if 'op' not in edges:
                    continue
                operator,oprow=edges.pop('op')
                causes=tuple(str(value) for role,(value,_) in edges.items() if role=='cause')
                roles={role:entity(value) for role,(value,_) in edges.items()
                       if role not in ('cause','precedes')}
                if not roles:
                    continue
                self.add_event(operator,roles,time=oprow.time,
                    epistemic=Epistemic.REPORTED if oprow.positive else Epistemic.DENIED,confidence=confidence,
                    evidence=proof(oprow,'report' if scope else 'language'),
                    identity='w:'+str(self._episode)+':'+str(interpretation)+':'+event,
                    causes=causes,interpretation=interpretation)

    def ingest_perception(self,track_ids,facts,time,source):
        self._clock=max(self._clock,int(time))
        ev=(Evidence(source,'perception'),)
        mapped={x:self.external_entity(x,str(x),('perceived',),ev) for x in track_ids}
        for fact in facts:
            relation,*args=fact
            if len(args)<1: continue
            subject=mapped.get(args[0])
            if subject is None: continue
            value=mapped.get(args[1],str(args[1])) if len(args)>1 else 'true'
            self.add_state(relation,subject,value,time=time,epistemic=Epistemic.OBSERVED,evidence=ev)
        return mapped

    def retract(self,source):
        """Rebuild projections and weights from surviving, source-owned contributions."""
        from .revision import withdraw
        withdraw(self,source)

    def export(self):
        from .schema_algebra import SchemaAlgebra
        projections=[dict(
            family=x.family,predicate=x.predicate,arguments=list(x.arguments),
            polarity=x.polarity,probability=x.probability,residual=x.residual,
            missing=list(x.missing),sources=list(x.sources),
            occurrences=list(x.occurrences),
            template=SchemaAlgebra._atom(x.template) if x.template else None,
        ) for x in self.schema_projections]
        return {
            'revision':6,'beam':self.beam,'entity_serial':self._entity_serial,
            'event_serial':self._event_serial,'episode':self._episode,'clock':self._clock,
            'mention_serial':self._mention_serial,'goal_serial':self._goal_serial,
            'interpretation_serial':self._interpretation_serial,
            'partial_serial':self._partial_serial,
            'frame_serial':self._frame_serial,'cause_serial':self._cause_serial,
            'content_serial':self._content_serial,'aspect_serial':self._aspect_serial,
            'inventory_serial':self._inventory_serial,
            'conditional_serial':self._conditional_serial,
            'quantity_serial':self._quantity_serial,'numeric_serial':self._numeric_serial,
            'collection_serial':self._collection_serial,
            'perspective_serial':self._perspective_serial,
            'path_serial':self._path_serial,'ordinal_serial':self._ordinal_serial,
            'boundary_serial':self._boundary_serial,
            'accounts':deepcopy(self.accounts),'account_seals':dict(self.account_seals),
            'readings':deepcopy(self.readings),'scalars':dict(self.scalars),'predicate_aliases':dict(self.predicate_aliases),
            'enclosures':sorted(self.enclosures),'destinations':sorted(self.destinations),
            'accumulators':sorted(self.accumulators),
            'content_links':[asdict(x) for x in self.content_links],
            'aspects':[asdict(x) for x in self.aspects],
            'inventories':[asdict(x) for x in self.inventories.values()],
            'entities':[asdict(x) for x in self.entities.values()],
            'states':[asdict(x) for x in self.states],
            'events':[asdict(x) for x in self.events],
            'temporal':[asdict(x) for x in self.temporal],
            'alternatives':[asdict(x) for x in self.alternatives.values()],
            'operator_alternatives':[asdict(x) for x in self.operator_alternatives.values()],
            'schemas':[asdict(x) for x in self.schemas.values()],
            'relation_schemas':[asdict(x) for x in self.relation_schemas.values()],
            'mentions':[asdict(x) for x in self.mentions.values()],
            'bindings':[[k,list(v)] for k,v in self.bindings.items()],
            'goals':[asdict(x) for x in self.goals.values()],
            'interpretations':[asdict(x) for x in self.interpretations.values()],
            'lexicon':[[k,list(v)] for k,v in self.lexicon.items()],
            'partials':[asdict(x) for x in self.partials.values()],
            'frames':[asdict(x) for x in self.frames.values()],
            'causes':[asdict(x) for x in self.causes.values()],
            'conditionals':[asdict(x) for x in self.conditionals.values()],
            'quantities':[asdict(x) for x in self.quantities],
            'numeric_transitions':[asdict(x) for x in self.numeric_transitions],
            'collections':[asdict(x) for x in self.collections.values()],
            'perspectives':[asdict(x) for x in self.perspectives],
            'paths':[asdict(x) for x in self.paths],
            'ordinals':[asdict(x) for x in self.ordinals],
            'schema_projections':projections,
            'role_constraints':[asdict(x) for x in self.role_constraints.values()],
            'boundaries':[asdict(x) for x in self.boundaries],
            'episodes':[asdict(x) for x in self.episodes],
            'ranker':self.ranker.export(),'grammar':self.grammar.export(),
            'learning':self.learning.export(),
            'revisions':self._export_revisions()}

    def _export_revisions(self):
        from .revision import export_revisions
        return export_revisions(self)

    @classmethod
    def load(cls,data):
        if data.get('revision') not in (1,2,3,4,5,6):
            raise ValueError('incompatible nucleus')
        model=cls(data.get('beam',32))
        def evidence(row):
            row=dict(row); row['evidence']=tuple(Evidence(**e) for e in row.get('evidence',()))
            return row
        model.readings=deepcopy(data.get('readings',{}))
        model.accounts=deepcopy(data.get('accounts',{}))
        model.account_seals=dict(data.get('account_seals',{}))
        model.scalars=dict(data.get('scalars',{}))
        model.predicate_aliases=dict(data.get('predicate_aliases',{}))
        for name in ('enclosures','destinations','accumulators'):
            setattr(model,name,set(data.get(name,())))
        legacy_content=[]
        model.content_links=[]
        for raw in data.get('content_links',()):
            if isinstance(raw,(tuple,list)):
                legacy_content.append(tuple(raw));continue
            row=evidence(raw) if 'evidence' in raw else dict(raw)
            if 'evidence' not in raw:row['evidence']=()
            model.content_links.append(ContentFrameLink(**row))
        model.aspects=[AspectLink(**evidence(x)) for x in data.get('aspects',())]
        model.inventories={}
        for raw in data.get('inventories',()):
            row=evidence(raw);item=InventoryFluent(**row)
            model.inventories[item.identity]=item
        model.entities={}
        for row in data.get('entities',()):
            row=dict(row)
            row['evidence']=[Evidence(**e) for e in row.get('evidence',())]
            item=EntityHypothesis(**row); model.entities[item.identity]=item
        model.states=[]
        for raw in data.get('states',()):
            row=evidence(raw)
            row['epistemic']=Epistemic(row['epistemic'])
            row.setdefault('polarity',-1 if row['epistemic']==Epistemic.DENIED else 1)
            row.setdefault('declared_end',row.get('end'))
            for field in ('dependencies','lineage'):
                row[field]=_immutable(row.get(field,()))
            model.states.append(StateFluent(**row))
        model.events=[]
        for raw in data.get('events',()):
            row=evidence(raw); row['epistemic']=Epistemic(row['epistemic']); row['causes']=tuple(row.get('causes',()))
            row['missing_roles']=tuple(row.get('missing_roles',()))
            row.setdefault('tense',''); row['aspect']=tuple(row.get('aspect',()))
            model.events.append(EventHypothesis(**row))
        model.temporal=[TemporalConstraint(**evidence(x)) for x in data.get('temporal',())]
        model.alternatives={}
        for raw in data.get('alternatives',()):
            row=evidence(raw); row['options']=tuple(tuple(x) for x in row['options']); row['constraints']=_immutable(row.get('constraints',()))
            item=IdentityAlternative(**row); model.alternatives[item.mention]=item
        model.operator_alternatives={}
        for raw in data.get('operator_alternatives',()):
            row=dict(raw)
            row['candidates']=tuple(tuple(x) for x in row.get('candidates',()))
            row['evidence']=tuple(Evidence(**x) if isinstance(x,dict) else x
                                  for x in row.get('evidence',()))
            row['updates']=tuple((x[0],tuple(tuple(y) for y in x[1]))
                                 for x in row.get('updates',()))
            item=OperatorAlternative(**row)
            model.operator_alternatives[item.form]=item
        model.schemas={}
        for raw in data.get('schemas',()):
            row=dict(raw)
            for key in ('role_names','preconditions','effects','sources','goal_effects'):
                if key in row:
                    row[key]=_immutable(row[key])
            row['alternatives']=tuple((float(x[0]),tuple(tuple(y) for y in x[1]))
                                      for x in row.get('alternatives',()))
            item=TransitionSchema(**row); model.schemas[item.name]=item
        model.relation_schemas={}
        for raw in data.get('relation_schemas',()):
            row=dict(raw)
            row['exclusive_values']=tuple(tuple(x) for x in row.get('exclusive_values',()))
            row['sources']=tuple(row.get('sources',()))
            item=RelationSchema(**row); model.relation_schemas[item.relation]=item
        model.mentions={}
        for raw in data.get('mentions',()):
            row=evidence(raw)
            row['bindings']=tuple(tuple(x) for x in row.get('bindings',()))
            row['features']=tuple(tuple(x) for x in row.get('features',()))
            item=Mention(**row); model.mentions[item.identity]=item
        model.bindings={str(k):tuple(tuple(x) for x in values)
                        for k,values in data.get('bindings',())}
        for mention,item in model.mentions.items():
            model.bindings.setdefault(mention,item.bindings)
        model.goals={}
        for raw in data.get('goals',()):
            row=evidence(raw); row['constraints']=tuple(tuple(x) for x in row.get('constraints',()))
            item=GoalHypothesis(**row); model.goals[item.identity]=item
        model.interpretations={}
        for raw in data.get('interpretations',()):
            row=evidence(raw)
            for key in ('bindings','operators','roles'):
                row[key]=tuple(tuple(x) for x in row.get(key,()))
            row['scope']=tuple(row.get('scope',()))
            row['modality']=Epistemic(row.get('modality',Epistemic.REPORTED))
            delta=row.get('delta',{})
            row['delta']=WorldDelta(*(_immutable(delta.get(field,()))
                                      for field in ('assertions','events','goals')))
            item=Interpretation(**row); model.interpretations[item.identity]=item
        model.lexicon={str(k):tuple(tuple(x) for x in values)
                       for k,values in data.get('lexicon',())}
        model.partials={}
        for raw in data.get('partials',()):
            row=dict(raw); row['concepts']=tuple(row.get('concepts',()))
            row['tokens']=tuple((str(x[0]),tuple(x[1]))
                                for x in row.get('tokens',()))
            item=PartialObservation(**row); model.partials[item.identity]=item
        model.frames={}
        for raw in data.get('frames',()):
            row=evidence(raw); row['roles']=tuple(tuple(x) for x in row.get('roles',()))
            row['modality']=Epistemic(row.get('modality',Epistemic.REPORTED))
            row['missing_roles']=tuple(row.get('missing_roles',()))
            row.setdefault('tense',''); row['aspect']=tuple(row.get('aspect',()))
            row['quantities']=tuple(tuple(x) for x in row.get('quantities',()))
            row['shades']=tuple(tuple(x) for x in row.get('shades',()))
            row['attributes']=tuple(tuple(x) for x in row.get('attributes',()))
            item=SemanticFrame(**row); model.frames[item.identity]=item
        # Reconstruct legacy untyped content only after frame identities exist.
        for index,(parent,child) in enumerate(legacy_content):
            p=parent if str(parent).startswith('frame:') else 'frame:'+str(parent)
            c=child if str(child).startswith('frame:') else 'frame:'+str(child)
            if p not in model.frames or c not in model.frames:continue
            owner=dict(model.frames[p].roles).get('actor','')
            proof=tuple(dict.fromkeys((*model.frames[p].evidence,*model.frames[c].evidence)))
            model.content_links.append(ContentFrameLink(
                'l'+str(index),p,c,owner,'content','unresolved','',
                'subject' if owner and owner==dict(model.frames[c].roles).get('actor') else '',
                '','',min(model.frames[p].confidence,model.frames[c].confidence),
                proof,model.frames[p].episode))
        model.causes={}
        for raw in data.get('causes',()):
            row=evidence(raw); item=CausalLink(**row); model.causes[item.identity]=item
        model.conditionals={}
        for raw in data.get('conditionals',()):
            row=evidence(raw)
            row['antecedents']=tuple(row.get('antecedents',()))
            row['consequents']=tuple(row.get('consequents',()))
            item=ConditionalRule(**row); model.conditionals[item.identity]=item
        model.quantities=[]
        for raw in data.get('quantities',()):
            row=evidence(raw)
            for field in ('dependencies','lineage'):
                row[field]=_immutable(row.get(field,()))
            model.quantities.append(QuantityFluent(**row))
        model.numeric_transitions=[]
        for raw in data.get('numeric_transitions',()):
            row=evidence(raw)
            for field in ('dependencies','lineage'):
                row[field]=_immutable(row.get(field,()))
            model.numeric_transitions.append(NumericTransition(**row))
        model.collections={}
        for raw in data.get('collections',()):
            row=evidence(raw); row['members']=tuple(tuple(x) for x in row.get('members',()))
            item=CollectionHypothesis(**row); model.collections[item.identity]=item
        model.perspectives=[]
        for raw in data.get('perspectives',()):
            row=evidence(raw);model.perspectives.append(PerspectiveLink(**row))
        model.paths=[]
        for raw in data.get('paths',()):
            row=evidence(raw);row.setdefault('qualifier','')
            model.paths.append(PathStep(**row))
        model.ordinals=[]
        for raw in data.get('ordinals',()):
            row=evidence(raw);row.setdefault('event','')
            model.ordinals.append(OrdinalConstraint(**row))
        from .schema_algebra import SchemaAlgebra,SchemaProjection
        model.schema_projections=[]
        for raw in data.get('schema_projections',()):
            template=(SchemaAlgebra._decode_atom(raw['template'])
                      if raw.get('template') else None)
            model.schema_projections.append(SchemaProjection(
                str(raw['family']),raw.get('predicate'),tuple(raw.get('arguments',())),
                int(raw.get('polarity',1)),float(raw.get('probability',1.)),
                float(raw.get('residual',0.)),tuple(raw.get('missing',())),
                tuple(raw.get('sources',())),tuple(raw.get('occurrences',())),template))
        model.role_constraints={}
        for raw in data.get('role_constraints',()):
            row=dict(raw); row['types']=tuple(tuple(x) for x in row.get('types',()))
            row['sources']=tuple(row.get('sources',()))
            item=RoleConstraint(**row); model.role_constraints[item.predicate,item.role]=item
        model.boundaries=[]
        for raw in data.get('boundaries',()):
            row=evidence(raw); row['cues']=tuple(row.get('cues',()))
            model.boundaries.append(EventBoundary(**row))
        model.episodes=[]
        for raw in data.get('episodes',()):
            row=dict(raw); row['entity_ids']=tuple(row['entity_ids']); row['state_range']=tuple(row['state_range']); row['event_range']=tuple(row['event_range'])
            row['setting']=tuple(tuple(x) for x in row.get('setting',()))
            row['goals']=tuple(row.get('goals',()))
            row['boundary_cues']=tuple(row.get('boundary_cues',()))
            model.episodes.append(Episode(**row))
        model.ranker=FactorRanker.load(data.get('ranker',{}))
        model.grammar=GrammarMemory.load(data.get('grammar',{}))
        model.learning=LearningController.load(data.get('learning',{}))
        model._wire_learning()
        model._entity_serial=data.get('entity_serial',len(model.entities))
        model._event_serial=data.get('event_serial',len(model.events))
        model._mention_serial=data.get('mention_serial',len(model.mentions))
        model._goal_serial=data.get('goal_serial',len(model.goals))
        model._interpretation_serial=data.get('interpretation_serial',len(model.interpretations))
        model._partial_serial=data.get('partial_serial',len(model.partials))
        model._frame_serial=data.get('frame_serial',len(model.frames))
        model._content_serial=data.get('content_serial',len(model.content_links))
        model._aspect_serial=data.get('aspect_serial',len(model.aspects))
        model._inventory_serial=data.get('inventory_serial',len(model.inventories))
        model._cause_serial=data.get('cause_serial',len(model.causes))
        model._conditional_serial=data.get('conditional_serial',len(model.conditionals))
        model._quantity_serial=data.get('quantity_serial',len(model.quantities))
        model._numeric_serial=data.get('numeric_serial',len(model.numeric_transitions))
        model._collection_serial=data.get('collection_serial',len(model.collections))
        model._perspective_serial=data.get('perspective_serial',len(model.perspectives))
        model._path_serial=data.get('path_serial',len(model.paths))
        model._ordinal_serial=data.get('ordinal_serial',len(model.ordinals))
        model._boundary_serial=data.get('boundary_serial',len(model.boundaries))
        model._episode=data.get('episode',1); model._clock=data.get('clock',0)
        model._episode_start=(len(model.states),len(model.events))
        model._external={}; model._episode_external={}; model._seen=set(); model._state_index=defaultdict(list)
        for row in model.states:
            model._state_index[row.relation,row.subject].append(row)
        from .revision import restore_revisions
        restore_revisions(model,data.get('revisions',{}))
        return model
