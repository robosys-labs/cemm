"""Stratified, query-local observations over a fixed source projection.

An observation reads a lower stratum; an ordinary rule may use its receipt.
Cycles that cross this read boundary are unresolved instead of selecting a
self-confirming or self-invalidating fixed point. Nothing is journalled here.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import json

from .model import Atom, Form, Ref, Var, Root, Proof, encode, decode
from .reasoning import (Reasoner, SOURCE_REASONING_WORK, SOURCE_REASONING_FACTS,
                        WorkLimit, _literal, _clauses, _compatible_sort,
                        free_vars, substitute, semantic_key, negate,clause_key,_condition)


def _digest(value):
    return sha256(json.dumps(encode(value),sort_keys=True,separators=(',',':')).encode()).hexdigest()


def _observed(answer):
    return {key:answer.get(key) for key in
            ('status','query','cognition','bindings','projection','trace')}


def _inspect(world, query, at, roots, provenance, observations,deferred_clauses=()):
    from .cognition import _Inspection
    return _Inspection(world,at,4096,64,8,frozen=(roots,provenance),
                       native_observations=observations,deferred_clauses=deferred_clauses).run(query)


@dataclass(frozen=True)
class NativeObservation:
    world: object
    query: object
    conclusion: object
    at: int
    stage: int
    roots: tuple
    provenance: dict
    prior: dict
    expected: str
    receipt: dict
    learning: tuple=()
    basis_digest: str=''
    deferred_clauses: frozenset=frozenset()
    _verified: dict=field(default_factory=dict,compare=False,repr=False)

    def verify(self):
        # Re-execute against the frozen projection, not membership in the
        # inference cache. A DAG shares replay of earlier immutable receipts.
        if 'result' not in self._verified:
            try:
                fresh=_inspect(self.world,self.query,self.at,self.roots,
                               self.provenance,self.prior,self.deferred_clauses)
                status=fresh.get('status')
                expected=self.query if status=='supported' else negate(self.query)
                self._verified['result']=(status in {'supported','denied'} and
                    expected==self.conclusion and
                    _digest(_observed(fresh))==self.expected)
            except (ValueError,TypeError,KeyError,WorkLimit,RecursionError):
                self._verified['result']=False
        return self._verified['result']

    def description(self):
        return {'query':encode(self.query),'conclusion':encode(self.conclusion),
                'snapshot_at':self.at,'stage':self.stage,
                'snapshot_digest':_digest(self.roots),'receipt':self.receipt,
                'native_basis_digest':self.basis_digest,
                'deferred_policy_digest':_digest(sorted(self.deferred_clauses,key=repr)),
                'scope':getattr(self.world,'chat_scope',None),
                'query_learning':list(self.learning),
                'proof_kind':'native_observation'}


def _cognitive(node, runtime_self):
    from .cognition import OPERATIONS,observer_atom
    operation=observer_atom(node)
    if operation is None or operation.predicate not in OPERATIONS:return False
    subject=dict(operation.roles).get('subject')
    return subject==runtime_self or (isinstance(subject,Var) and
                                    _compatible_sort(subject.sort,runtime_self))


def _overlap(left,right):
    """Conservative typed overlap without manufacturing a substitution."""
    if isinstance(left,Var):return isinstance(right,Var) or _compatible_sort(left.sort,right)
    if isinstance(right,Var):return _compatible_sort(right.sort,left)
    if isinstance(left,Atom):
        return (isinstance(right,Atom) and left.predicate==right.predicate and
                dict(left.roles).keys()==dict(right.roles).keys() and
                all(_overlap(value,dict(right.roles)[role]) for role,value in left.roles))
    if isinstance(left,Form):
        return (isinstance(right,Form) and left.op==right.op and
                len(left.args)==len(right.args) and
                all(_overlap(a,b) for a,b in zip(left.args,right.args)))
    return left==right


def _content_dependencies(node,runtime_self):
    """Return observed ordinary goals, or a topic whose content is inspected."""
    from .cognition import observer_atom,OBSERVATION_FORMS
    condition=_condition(node)
    if condition is not None and _cognitive(node,runtime_self):
        if isinstance(condition[0],Form) and condition[0].op in OBSERVATION_FORMS:
            return [] # Capability inspects the registered contract, not assertions.
        operation=observer_atom(node);roles=dict(operation.roles)
        if operation.predicate in {'know_that','can_answer','sense_state'}:
            return _content_dependencies(roles['content'],runtime_self)
        return [('topic',roles.get('object'))]
    if isinstance(node,Form) and node.op in {'and','or','not','question'}:
        return [pair for child in node.args for pair in _content_dependencies(child,runtime_self)]
    return [('meaning',node)]


def _affects(head,dependency,runtime_self):
    kind,target=dependency
    if kind=='meaning':
        a=_literal(head);b=_literal(target)
        # Either sign can alter conflict/answerability of a proposition.
        return _overlap(a[0] if a else head,b[0] if b else target)
    from .cognition import _refs,_informative
    if not _informative(head):return False
    if isinstance(target,Var):return True
    if not isinstance(target,Ref) or target.sort=='operation':return False
    refs=tuple(_refs(head))
    if free_vars(head):return True
    return (target in refs or target.sort=='topic' and
            any(ref.name.casefold()==target.name.casefold() for ref in refs))


def _plan(clauses,runtime_self,limit=16000):
    """Predicate/reference-sensitive SCCs with strict observation edges."""
    n=len(clauses);edges=[{} for _ in clauses];work=0
    native={i for i,c in enumerate(clauses) if any(_cognitive(p,runtime_self) for p in c.body)}
    for consumer,clause in enumerate(clauses):
        for premise in clause.body:
            observed=_cognitive(premise,runtime_self)
            deps=_content_dependencies(premise,runtime_self) if observed else [('meaning',premise)]
            for producer,source in enumerate(clauses):
                work+=1
                if work>limit:raise WorkLimit('observation_dependency_budget')
                if any(_affects(source.head,d,runtime_self) for d in deps):
                    edges[producer][consumer]=max(edges[producer].get(consumer,0),int(observed))
    serial=0;stack=[];active=set();numbers={};low={};components=[]
    def visit(v):
        nonlocal serial
        numbers[v]=low[v]=serial;serial+=1;stack.append(v);active.add(v)
        for w in edges[v]:
            if w not in numbers:visit(w);low[v]=min(low[v],low[w])
            elif w in active:low[v]=min(low[v],numbers[w])
        if low[v]==numbers[v]:
            group=[]
            while True:
                w=stack.pop();active.remove(w);group.append(w)
                if w==v:break
            components.append(group)
    for v in range(n):
        if v not in numbers:visit(v)
    owner={v:i for i,group in enumerate(components) for v in group}
    cyclic={owner[v] for v in range(n) for w,strict in edges[v].items()
            if strict and owner[v]==owner[w]}
    blocked={v for v in native if owner[v] in cyclic}
    parents={i:{} for i in range(len(components))}
    for v in range(n):
        for w,strict in edges[v].items():
            if owner[v]!=owner[w]:
                parents[owner[w]][owner[v]]=max(parents[owner[w]].get(owner[v],0),strict)
    levels={}
    def level(group):
        if group not in levels:
            levels[group]=max((level(p)+weight for p,weight in parents[group].items()),default=0)
        return levels[group]
    for group in parents:level(group)
    return native,blocked,{i:level(owner[i])+1 for i in native},edges


def cognitive_reasoner(world, roots, provenance, at=None):
    """Build native observation strata; append only query-local roots.

    `roots` and `provenance` are owned by this answer. The world and journal
    remain unchanged. The returned metadata states every deferred condition.
    """
    at=world.step if at is None else at
    from .cognition import epistemic_predicates,observer_atom
    observations={};deferred=frozenset()
    def build():
        return Reasoner(roots,max_work=SOURCE_REASONING_WORK,
            max_facts=SOURCE_REASONING_FACTS,runtime_self=world.self_ref,
            native_observations=observations,runtime_epistemic=epistemic_predicates(world),
            deferred_clauses=deferred)
    reasoner=build()
    clauses=tuple(reasoner.rules)
    if not any(_cognitive(p,world.self_ref) for c in clauses for p in c.body):
        return reasoner,None
    # Freeze labels, learned contracts, attribution and source metadata as well
    # as terms. Reviewed seed dictionaries are immutable across world forks.
    observation_world=world.fork()
    basis_digest=_digest({'seed':world.seed,'native_words':getattr(world,'native_words',{})})
    metadata={'semantics':'stratified_snapshot','snapshot_at':at,
              'observations':{},'deferred':[],'complete':True}
    try:native,blocked,levels,edges=_plan(clauses,world.self_ref)
    except (WorkLimit,RecursionError) as exc:
        metadata['deferred']=[{'reason':str(exc)}];metadata['complete']=False
        reasoner.complete=False;reasoner.reasons.append('observation_dependency_incomplete')
        return reasoner,metadata
    affected=set(blocked)
    pending=list(blocked)
    while pending:
        for target in edges[pending.pop()]:
            if target not in affected:affected.add(target);pending.append(target)
    blocked|=native & affected
    deferred=frozenset(clause_key(clauses[i]) for i in blocked)
    if deferred:reasoner=build()
    for i in sorted(blocked):
        metadata['deferred'].append({'reason':'cognitive_dependency_cycle',
            'rule':encode(clauses[i].proof.conclusion),
            'condition':encode(Form('and',clauses[i].body)) if len(clauses[i].body)>1 else encode(clauses[i].body[0])})
    keys=set();attempts=0
    stages=sorted({levels[i] for i in native-blocked})
    for stage in stages:
        if stage>8:
            metadata['deferred'].append({'reason':'observation_stage_budget','stage':stage});break
        frozen_roots=tuple(roots);frozen_provenance=dict(provenance);prior=dict(observations)
        added=False
        for i in sorted(native-blocked):
            if levels[i]!=stage:continue
            clause=clauses[i]
            ordinary=tuple(p for p in clause.body if not _cognitive(p,world.self_ref))
            cognitive=tuple(p for p in clause.body if _cognitive(p,world.self_ref))
            reasoner.work=0
            try:bindings=[binding for binding,_ in reasoner._solutions(ordinary)]
            except WorkLimit:
                metadata['deferred'].append({'reason':'observation_binding_budget'});continue
            # A closed observation is independent of an existential witness
            # that the ordinary evaluator may discharge locally afterwards.
            if not bindings and any(not free_vars(p) for p in cognitive):bindings=[{}]
            for binding in bindings:
                for premise in cognitive:
                    query=substitute(premise,binding)
                    subject=dict(observer_atom(query).roles).get('subject')
                    if isinstance(subject,Var):query=substitute(query,{subject:world.self_ref})
                    if not _cognitive(query,world.self_ref):continue
                    key=semantic_key(query)
                    if key in keys:continue
                    keys.add(key);attempts+=1
                    if attempts>64:
                        metadata['deferred'].append({'reason':'observation_count_budget'});break
                    answer=_inspect(observation_world,query,at,frozen_roots,frozen_provenance,prior,deferred)
                    # Open goals never become a fact. A preceding ordinary
                    # premise must bind their operands to an existing identity.
                    if free_vars(query):
                        metadata['deferred'].append({'reason':'observation_operand_unbound','query':encode(query)});continue
                    receipt=answer.get('cognition',{})
                    if answer['status'] not in {'supported','denied'}:
                        metadata['deferred'].append({'reason':'observation_unresolved','query':encode(query),'status':answer['status']});continue
                    if not receipt.get('inspection_verified') or receipt.get('absence_based') and not receipt.get('search_complete'):
                        metadata['deferred'].append({'reason':'observation_incomplete','query':encode(query)});continue
                    conclusion=query if answer['status']=='supported' else negate(query)
                    record=NativeObservation(observation_world,query,conclusion,at,stage,frozen_roots,
                        frozen_provenance,prior,_digest(_observed(answer)),receipt,
                        tuple(answer.get('query_learning',())),basis_digest,deferred)
                    identifier='native_inspection:'+_digest((encode(query),stage,at,_digest(frozen_roots)))
                    if identifier in provenance:raise ValueError('native_observation_identity_collision')
                    observations[identifier]=record
                    roots.append(Root(identifier,world.source,'Native inspection of a frozen source view',conclusion,'observation'))
                    # Absence depends on the complete projection. Positive
                    # observations retain the exact supplying source traces.
                    basis=frozen_provenance.values() if receipt.get('absence_based') else answer.get('projection',{}).values()
                    deps=tuple(dict.fromkeys(dep for row in basis for dep in row.get('dependencies',())))
                    provenance[identifier]={'rule':'native_knowledge_observation','dependencies':deps,
                                           'observation':record.description()}
                    metadata['observations'][identifier]=record.description();added=True
        if added:reasoner=build()
        if attempts>64:break
    metadata['complete']=not metadata['deferred'] and reasoner.complete
    # Deferred rules are a reported limit, never an invented negative fact.
    if metadata['deferred']:
        reasoner.complete=False;reasoner.reasons.append('cognitive_observation_deferred')
    return reasoner,metadata
