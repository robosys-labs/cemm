"""Native, bounded observation of the current meaning state.

The lexicon names these operations; it does not implement them.  Knowledge is
read from the same current projections as ordinary questions, never from a
second database of ``knows`` flags.  An assertion about knowing cannot certify
the running system's own knowledge.  Descriptions of other agents retain the
ordinary source semantics.
"""
from dataclasses import dataclass
from types import MappingProxyType

from .model import Atom, Form, Ref, Var, atom, decode, encode


@dataclass(frozen=True)
class CognitiveOperation:
    roles: tuple
    mode: str
    accepts_open_target: bool = True


OPERATIONS = MappingProxyType({
    'know': CognitiveOperation(('subject', 'object'), 'inspect'),
    'know_that': CognitiveOperation(('subject', 'content'), 'inspect'),
    'knowledge': CognitiveOperation(('subject', 'object', 'content'), 'inspect'),
    'learn': CognitiveOperation(('subject', 'object'), 'acquire'),
    'can_answer': CognitiveOperation(('subject', 'content'), 'inspect'),
    'sense_state': CognitiveOperation(('subject', 'content'), 'inspect', False),
})
OBSERVATION_FORMS = frozenset({'capable', 'capability'})


def epistemic_predicates(world):
    return frozenset(name for name,spec in world.seed.get('frames',{}).items()
                     if spec.get('epistemic_report'))


def observer_atom(node):
    """The operation inspected by a signed literal or native modal observer."""
    while isinstance(node,Form) and node.op=='not':node=node.args[0]
    if isinstance(node,Form) and node.op in OBSERVATION_FORMS:node=node.args[0]
    return node if isinstance(node,Atom) else None


def contract_shape(node):
    """Return None for other operator families, otherwise its exact shape."""
    spec = OPERATIONS.get(node.predicate) if isinstance(node, Atom) else None
    return None if spec is None else set(dict(node.roles)) == set(spec.roles)


def literal_problem(node):
    if contract_shape(node) is None:
        return None
    if not contract_shape(node):
        return 'cognitive_role_shape'
    roles = dict(node.roles)
    if not isinstance(roles['subject'], (Ref, Var)):
        return 'cognitive_subject_requires_reference'
    if 'object' in roles and not isinstance(roles['object'], (Ref, Var)):
        return 'cognitive_target_requires_reference'
    if (isinstance(roles.get('object'), Var) and
            roles['object'].sort not in {'entity', 'kind', 'topic', 'operation', 'reference', 'any'}):
        return 'cognitive_target_requires_reference_sort'
    content = roles.get('content')
    if content is not None and not (
            isinstance(content, (Atom, Form)) or
            isinstance(content, Var) and content.sort in {'meaning', 'proposition', 'any'}):
        return 'cognitive_content_requires_meaning'
    return None


def is_self(world, ref):
    """Only a host-established identity can denote the running agent."""
    return ref == world.self_ref or ref in getattr(world, 'runtime_self_refs', ())


def historical_self_report(world, node):
    """Label source-relative past reports without dispatching current cognition."""
    if isinstance(node, Form) and node.op in {'question', 'not'}:
        return historical_self_report(world, node.args[0])
    if not isinstance(node, Form) or node.op != 'past':return None
    child = node.args[0]
    if (not isinstance(child, Atom) or child.predicate not in epistemic_predicates(world)
            or not is_self(world, dict(child.roles).get('subject'))):return None
    return {'kind': 'historical_source_report', 'operation': child.predicate,
            'meaning': encode(node), 'runtime_history_verified': False}


def reserved_runtime_literal(node, runtime_self, epistemic=()):
    """Source assertions cannot define a running cognitive operation's state.

    The source tree remains inspectable as a report.  This boundary also
    applies after conjunction elimination, quantified instantiation or a rule
    conclusion, so an indirect assertion cannot bypass native introspection.
    """
    node=observer_atom(node)
    return (node is not None and node.predicate in (set(OPERATIONS)|set(epistemic)) and
            dict(node.roles).get('subject') == runtime_self)


def _direct(world, node):
    if isinstance(node, Atom):
        return (node.predicate in (set(OPERATIONS)|epistemic_predicates(world)) and
                is_self(world, dict(node.roles).get('subject')))
    if isinstance(node, Form) and node.op in {'question', 'not', 'and', 'or'}:
        return any(_direct(world, child) for child in node.args)
    if isinstance(node, Form) and node.op in OBSERVATION_FORMS:
        child = node.args[0]
        return (isinstance(child, Atom) and child.predicate in (set(OPERATIONS)|epistemic_predicates(world)) and
                is_self(world, dict(child.roles).get('subject')))
    return False


def _refs(value):
    if isinstance(value, Ref):
        yield value
    elif isinstance(value, Atom):
        for _, child in value.roles:
            yield from _refs(child)
    elif isinstance(value, Form):
        for child in value.args:
            yield from _refs(child)
        yield from _refs(value.domain)


def _informative(node,world=None):
    """Retain a whole source proposition, without exporting scoped content.

    Naming, asking, and claiming familiarity do not supply subject knowledge.
    A conditional or attributed proposition can itself be known as a report;
    its inner proposition never becomes an independent fact here.
    """
    if isinstance(node, Atom):
        if (world is not None and
                world.seed.get('frames',{}).get(node.predicate,{}).get('epistemic_report') and
                not any(isinstance(child,(Atom,Form)) for _,child in node.roles)):
            return False
        if node.predicate in set(OPERATIONS) | {
                'designation', 'inquiry', 'intention', 'goal', 'intended',
                'described', 'unresolved_action', 'unresolved_nominal',
                'unresolved_fragment', 'unresolved_property'}:
            return False
        # Situation wrappers merely label another source node.  The ordinary
        # projection already provides any independently usable content.
        if node.predicate == 'situation':
            return False
        return all(_informative(child,world) for _, child in node.roles
                   if isinstance(child, (Atom, Form)))
    if isinstance(node, Form):
        return node.op not in {'question', 'request'} and all(
            _informative(child,world) for child in node.args)
    return False


def _plain_content(node):
    """Erase only a bare, non-occurring descriptive envelope in a query."""
    if isinstance(node, Atom) and node.predicate == 'qualified':
        roles = dict(node.roles)
        if set(roles) == {'content', 'occurrence'} and roles['occurrence'] is False:
            return _plain_content(roles['content'])
    if isinstance(node, Form) and node.op in {'and', 'or', 'not', 'contrast'}:
        return Form(node.op, tuple(_plain_content(child) for child in node.args))
    return node


def _operation_topic_candidates(world, label, at, *, resolutions=None):
    """Resolve a lexical address to an implemented current contract.

    A goal may predate its lexical definition. Reconcile it in the native
    observer too, rather than relying on a later English query to replace its
    target. Source traces and lexical prerequisite IDs remain separate.
    """
    from .grounding_contracts import expression_contract
    from .native_contracts import BUILTIN_ROLES
    from .external_learning import reading_definition_evidence
    proposals=[];resolution=None
    def propose(name, dependencies=()):
        expression=expression_contract(world.seed,name)
        if expression is not None:
            name=expression['id']
            dependencies=(*dependencies,*expression.get('dependencies',()))
        elif (name not in world.seed.get('frames',{}) and
              name not in world.seed.get('relations',{}) and name not in BUILTIN_ROLES):
            return
        frame=world.seed.get('frames',{}).get(name,{})
        if frame.get('derived_expression') and expression is None:return
        learned=getattr(world,'learned_frames',{}).get(name)
        if learned:dependencies=(*dependencies,learned)
        reference=Ref(name,'operation')
        proposals.append((reference,set(dependencies)))
        if resolution is not None and resolutions is not None:resolutions[reference]=resolution
    surface=world.seed.get('predicate_phrases',{}).get(label,label)
    if (surface not in world.forms and surface not in world.seed.get('frames',{})
            and surface not in world.seed.get('relations',{}) and surface not in BUILTIN_ROLES
            and expression_contract(world.seed,label) is None
            and label not in getattr(world,'native_words',{})):
        from .lexical_reconciliation import rank_labels,MIN_MARGIN
        native={key for key,row in getattr(world,'native_words',{}).items()
                if row['piece']['type'] in {'action','expression','cognitive','computation'}}
        candidates=rank_labels(label,set(world.forms)|native)
        def identity(value):
            expression=expression_contract(world.seed,value)
            if expression is not None:return expression['id']
            if value in world.forms:return world.forms[value]
            piece=world.native_words.get(value,{}).get('piece',{})
            return piece.get('contract',piece.get('frame',piece.get('operation')))
        if candidates and all(identity(row['target'])==identity(candidates[0]['target'])
                              for row in candidates if candidates[0]['score']-row['score']<MIN_MARGIN):
            resolution={**candidates[0],'candidates':candidates,'revisable':True,
                        'category':'native_binding' if candidates[0]['target'] in native else 'action'}
            label=resolution['target'];surface=world.seed.get('predicate_phrases',{}).get(label,label)
        elif candidates:
            # A lexical tie is a finite set of possible implemented meanings,
            # not evidence that the unrecognized spelling names no operation.
            # Each selected surface is already in the operation inventory, so
            # this recursion cannot start another approximate search.
            alternatives={}
            for candidate in candidates:
                if candidates[0]['score']-candidate['score']>=MIN_MARGIN:continue
                for reference,traces,learning in _operation_topic_candidates(world,candidate['target'],at):
                    owned=alternatives.setdefault(reference,(set(),set()))
                    owned[0].update(traces);owned[1].update(learning)
                    if resolutions is not None:
                        resolutions[reference]={**candidate,'candidates':candidates,'revisable':True,
                            'selection':'candidate','category':'native_binding' if candidate['target'] in native else 'action'}
            return tuple((reference,tuple(sorted(traces)),tuple(sorted(learning)))
                         for reference,(traces,learning) in alternatives.items())
    expression=expression_contract(world.seed,label)
    dependency=world.learned_forms.get(label) or world.learned_forms.get(surface)
    if expression is not None:
        propose(expression['id'],(dependency,) if dependency else ())
    elif surface in world.forms:
        propose(world.forms[surface],(dependency,) if dependency else ())
    elif surface in world.seed.get('frames',{}) or surface in world.seed.get('relations',{}) or surface in BUILTIN_ROLES:
        propose(surface)
    entry=getattr(world,'native_words',{}).get(label)
    if entry:
        piece=entry['piece'];typ=piece['type']
        name=(piece.get('contract') if typ=='expression' else piece.get('frame') if typ=='action'
              else piece.get('operation') if typ=='cognitive'
              else 'compute:'+piece['operation'] if typ=='computation' else None)
        if name is not None:propose(name,(entry['id'],*entry.get('schema_dependencies',())))
    definitions=getattr(world,'reading_definitions',{})
    gaps=getattr(world,'gaps',())
    evidence={}
    def source_evidence(identifier):
        if identifier in evidence:return evidence[identifier]
        record=definitions[identifier]
        sources=set(record.get('equivalent_sources',[record.get('source')]))
        found=None
        for gap in gaps:
            if gap.get('input') not in sources:continue
            item=reading_definition_evidence(world,gap,at)
            if item is not None and identifier in item['definition_ids']:
                found=item;break
        evidence[identifier]=found
        return found
    resolved={}
    for reference,dependencies in proposals:
        traces=set();learning=set(dependencies);valid=True
        for identifier in tuple(dependencies):
            if identifier not in definitions:continue
            item=source_evidence(identifier)
            if item is None:valid=False;break
            traces.update(item['source_traces']);learning.update(item['definition_ids'])
        if not valid:continue
        existing=resolved.setdefault(reference,(set(),set()))
        existing[0].update(traces);existing[1].update(learning)
    return tuple((reference,tuple(sorted(traces)),tuple(sorted(learning)))
                 for reference,(traces,learning) in resolved.items())


def topic_candidates(world, target, *, at=None, kind_refs=None, with_learning=False, resolutions=None):
    """Reconcile an address against existing identities, without introducing one.

    A deferred topic is a source-owned label, not a class assertion.  Returning
    multiple candidates is deliberate: a class and a named individual can
    legitimately share a label.  Dependencies belong to the resolving source.
    """
    if not isinstance(target, Ref) or target.sort != 'topic':
        return ()
    at = world.step if at is None else at
    label = target.name.casefold()
    matches = {}
    def add(ref, dependencies=()):
        matches.setdefault(ref, set()).update(dependencies)
    for ref, entity in world.entities.items():
        trace = world.traces.get(entity.introduction)
        if (not entity.provisional and trace is not None and trace.step <= at
                and world.reference_visible(ref)
                and label in {entity.label.casefold(), (entity.display or '').casefold()}):
            add(ref, (entity.introduction,))
    for ref, trace in world.designations(label):
        if world.traces[trace].step <= at:
            add(ref, (trace,))
    # Reconcile a topic against the same graded kind inventory used by nouns.
    # Exact existing participants retain priority over a similar concept.
    kind_labels={label:None}
    if not matches:
        from .lexical_reconciliation import select_form,rank_forms,MIN_SCORE,MIN_MARGIN
        selected=select_form(world,label,category='kind',record=False,at=at)
        if selected is not None:
            kind_labels={selected['target']:selected}
        else:
            candidates=rank_forms(world,label,category='kind',at=at)
            if candidates and candidates[0]['score']>=MIN_SCORE:
                kind_labels={row['target']:{**row,'candidates':candidates,'selection':'candidate'}
                             for row in candidates
                             if candidates[0]['score']-row['score']<MIN_MARGIN}
    for kind_label,selected in kind_labels.items():
        kind=Ref(kind_label,'kind')
        if selected is not None and resolutions is not None:
            resolutions[kind]={**selected,'revisable':True}
        if kind_label in world.seed['kinds']:
            add(kind)
        if kind_refs is not None and kind in kind_refs:
            add(kind)
        # Retain the actual source dependencies even when a precomputed
        # mention inventory supplies the membership lookup.
        for trace, (meaning, _) in world.claims.items():
            if world.traces[trace].step <= at and kind in _refs(meaning):
                add(kind, (trace,))
        for record in getattr(world, 'active_roots', {}).values():
            trace = record.get('trace')
            if (trace in world.traces and world.traces[trace].step <= at
                    and kind in _refs(record.get('root'))):
                add(kind, (trace,))
    # A spelling does not capture a reconciled participant or established
    # concept merely because it also names a verb. Ambiguity among those
    # identities remains visible; only an otherwise open address reaches the
    # implemented operation vocabulary.
    if not matches:
        operations=_operation_topic_candidates(world,label,at,resolutions=resolutions)
        return operations if with_learning else tuple((ref,traces) for ref,traces,_ in operations)
    rows=tuple((ref,tuple(sorted(deps)),()) for ref,deps in matches.items())
    return rows if with_learning else tuple((ref,traces) for ref,traces,_ in rows)


def reconcile_reports(world, rows, at=None):
    """Project a deferred report target only when later identity is unambiguous.

    Preserve the original owner, sign and complete proposition.  No report is
    promoted to runtime knowledge and no content is extracted from a quotation,
    condition or other scope.  Retraction naturally removes the projection.
    """
    cache = {}
    for row in rows:
        yield row
        node, dependencies, _ = row[:3]
        wrappers=[];body=node
        # Resolving a deferred address does not move its assertion in time or
        # change its sign. Report, quote and conditional scopes stay opaque.
        while isinstance(body,Form) and body.op in {'not','past'}:
            wrappers.append(body.op);body=body.args[0]
        if not isinstance(body, Atom):
            continue
        roles = dict(body.roles)
        concept_roles=world.seed.get('frames',{}).get(body.predicate,{}).get('concept_roles',())
        deferred=[(role,roles.get(role)) for role in concept_roles
                  if isinstance(roles.get(role),Ref) and roles[role].sort=='topic']
        if not deferred:
            continue
        resolved_roles=dict(roles);basis=[];learning=[]
        for role,target in deferred:
            if target not in cache:cache[target]=topic_candidates(world,target,at=at,with_learning=True)
            matches=cache[target]
            if len(matches)==1:
                resolved_roles[role]=matches[0][0];basis.extend(matches[0][1]);learning.extend(matches[0][2])
        if resolved_roles==roles:continue
        replacement = atom(body.predicate, **resolved_roles)
        for wrapper in reversed(wrappers):replacement=Form(wrapper,(replacement,))
        result = (replacement, tuple(dict.fromkeys((*dependencies, *basis))),
                  'cognitive_topic_reference')
        if learning:
            ownership=dict(row[3]) if len(row)==4 and row[3] is not None else {}
            ownership['lexical_refs']=tuple(dict.fromkeys((*ownership.get('lexical_refs',()),*learning)))
            yield (*result,ownership)
        else:
            yield (*result, row[3]) if len(row) == 4 else result


class _Inspection:
    def __init__(self, world, at, max_work, max_facts, max_depth, *, frozen=None,
                 native_observations=None,deferred_clauses=()):
        self.world = world
        self.at = world.step if at is None else at
        self.limit = max_work
        self.work = 0
        self.max_facts = max_facts
        self.max_depth = max_depth
        self.exhausted = False
        self.roots = self.provenance = self.reasoner = None
        self.index = {}
        self.encounters = {}
        self.mentions = set()
        self.gaps = {}
        self.snap_complete = bool(getattr(world, 'cognitive_snapshot_complete', True))
        self.fact_cache = {}
        self.stack = set()
        self.frozen=frozen
        self.native_observations=native_observations or {}
        self.deferred_clauses=deferred_clauses
        self.observation_stages=None

    def spend(self, amount=1):
        self.work += amount
        if self.work > self.limit:
            self.exhausted = True
            return False
        return True

    def snapshot(self):
        if self.roots is not None:
            return
        from .reasoning import Reasoner, SOURCE_REASONING_WORK, SOURCE_REASONING_FACTS
        if self.frozen is not None:
            self.roots,self.provenance=self.frozen
            self.reasoner=Reasoner(self.roots,max_work=SOURCE_REASONING_WORK,
                max_facts=SOURCE_REASONING_FACTS,runtime_self=self.world.self_ref,
                native_observations=self.native_observations,
                runtime_epistemic=epistemic_predicates(self.world),
                deferred_clauses=self.deferred_clauses)
        else:
            self.roots,self.provenance=self.world.projected(self.at)
            from .observation import cognitive_reasoner
            self.reasoner,self.observation_stages=cognitive_reasoner(
                self.world,self.roots,self.provenance,self.at)
        if not self.reasoner.complete:self.snap_complete=False
        seen = set()
        for root in self.roots:
            if not self.spend():
                self.snap_complete = False
                break
            refs = set(_refs(root.node))
            self.mentions.update(refs)
            for ref in refs:self.encounters.setdefault(ref,[]).append(root)
            if root.node in seen or not _informative(root.node,self.world):
                continue
            seen.add(root.node)
            for ref in refs:
                self.index.setdefault(ref, []).append(root.node)
        # Available knowledge includes supported consequences. Scoped source
        # content remains intact; only the existing reasoner exposes a fact.
        for proof in self.reasoner.facts.values():
            if not self.spend():self.snap_complete=False;break
            meaning=proof.conclusion
            refs=set(_refs(meaning));self.mentions.update(refs)
            if meaning in seen or not _informative(meaning,self.world):continue
            seen.add(meaning)
            for ref in refs:self.index.setdefault(ref,[]).append(meaning)
        # A retained fragment is familiarity plus an explicit unresolved need.
        # It never becomes a positive fact merely by being mentioned here.
        from .relational import active_gaps
        for gap in active_gaps(self.world, self.at):
            if not self.spend():
                self.snap_complete = False
                break
            refs = set(_refs(decode(gap.get('detail', {}).get('meaning'))))
            self.mentions.update(refs)
            for ref in refs:
                self.gaps.setdefault(ref, []).append({
                    'input': gap.get('input'), 'reason': gap.get('reason')})
        if getattr(getattr(self.world, 'active_attention', None), 'pending', ()):
            self.snap_complete = False

    def fact(self, node):
        if node in self.fact_cache:
            return self.fact_cache[node]
        if not self.spend():
            return None
        from .reasoning import proof_dependency_status
        answer = self.reasoner.query(node)
        ids = [row['id'] for row in answer.evidence]
        projection = {key: self.provenance[key] for key in ids}
        trace = self.world.explain_trace(
            dep for row in projection.values() for dep in row['dependencies'])
        verified = bool(answer.proof) and all(self.reasoner.verify(p) for p in answer.proof)
        conflicts, complete = proof_dependency_status(self.reasoner, answer.proof)
        status = 'conflict' if conflicts and answer.status == 'supported' else answer.status
        row = {'meaning': encode(node), 'status': status,
               'native_complete': answer.complete,
               'premise_derivation_valid': verified,
               'dependency_check_complete': complete,
               'dependency_conflicts': conflicts,
               'projection': projection, 'trace': trace,
               'bindings': answer.bindings, 'binding_results': answer.binding_results,
               'reasons': answer.reasons}
        from .grounding import answer_coverage
        from .lexical_reconciliation import annotate_answer
        row['coverage']=answer_coverage(self.world,node,self.at,projection,trace)
        row['native_complete'] &= not row['coverage']['blocking']
        annotate_answer(row,node,node,[])
        if row.get('interpretation_dependent'):row['native_complete']=False
        observations=getattr(self.reasoner,'native_observations',{})
        learning={dep for identifier in ids if identifier in observations
                  for dep in observations[identifier].learning}
        learning.update(dep for value in projection.values()
                        for dep in value.get('ownership',{}).get('lexical_refs',()))
        if learning:row['query_learning']=sorted(learning)
        self.fact_cache[node] = row
        return row

    def answer(self, node, status, receipt, *, bindings=(), rows=(), inspection=True):
        projection = {key: value for row in rows for key, value in row.get('projection', {}).items()}
        trace = {key: value for row in rows for key, value in row.get('trace', {}).items()}
        active = bool(getattr(self.world, 'active_reading', False))
        search_complete = receipt.get('search_complete', not self.exhausted)
        receipt.update(mode='inspect', committed=False, authorizes_action=False,
                       snapshot_at=self.at, work=self.work,
                       inspection_verified=bool(inspection),
                       search_complete=bool(search_complete),
                       knowledge_is_exhaustive=False)
        if self.observation_stages is not None:
            receipt['observation_stages']=self.observation_stages
        answer = {'status': status, 'query': encode(node), 'at': self.at,
                  'bindings': list(bindings), 'binding_results': [],
                  'projection': projection, 'trace': trace,
                  'coverage': {'blocking': [], 'irrelevant': []},
                  'gaps': [], 'cognition': receipt,
                  # This observation is reproducible, but is not a Reasoner
                  # theorem.  Source proof and inspection must stay separate.
                  'proof_verified': False, 'inspection_verified': bool(inspection),
                  'premise_derivation_valid': bool(rows) and all(
                      row.get('premise_derivation_valid', False) for row in rows),
                  'dependency_check_complete': all(
                      row.get('dependency_check_complete', True) for row in rows),
                  'dependency_conflicts': [item for row in rows
                      for item in row.get('dependency_conflicts', ())],
                  'native_complete': bool(search_complete and status != 'unknown'),
                  'complete': bool(not active and search_complete and status != 'unknown'),
                  'scope': 'preferred_hypothesis' if active else 'source-relative'}
        learning={dep for row in rows for dep in row.get('query_learning',())}
        learning.update(dep for row in receipt.get('lexical_bindings',())
                        for dep in row.get('dependencies',()))
        if learning:answer['query_learning']=sorted(learning)
        from .lexical_reconciliation import annotate_answer
        annotate_answer(answer,node,node,[])
        if answer.get('interpretation_dependent'):
            receipt['interpretation_dependent']=True
            receipt['lexical_interpretation']=answer['lexical_interpretation']
            receipt['search_complete']=False
            if receipt.get('state') in {'known','competent','sensed'}:receipt['state']='partial'
            if 'decisive' in receipt:receipt['decisive']=False
            if 'can_supply_partial_answer' in receipt:receipt['can_supply_partial_answer']=True
            answer['native_complete']=False
        return answer

    def topic(self, node, target, selector=None):
        if target.sort == 'topic':
            self.snapshot()
            resolutions={}
            matches = topic_candidates(self.world, target, at=self.at, kind_refs=self.mentions,
                                       with_learning=True,resolutions=resolutions)
            if len(matches) > 1:
                return self.answer(node, 'unknown', {
                    'operation': node.predicate, 'target': encode(target),
                    'state': 'unresolved', 'reason': 'cognitive_target_ambiguous',
                    'candidates': encode([ref for ref, _, _ in matches[:self.max_facts]]),
                    'candidates_truncated': len(matches) > self.max_facts, 'facts': [],
                    'candidate_resolutions': [
                        {'target':encode(ref),'lexical_resolution':resolutions.get(ref),
                         'resolution_trace':self.world.explain_trace(basis),
                         'resolution_dependencies':list(learning)}
                        for ref,basis,learning in matches[:self.max_facts]],
                    'candidate_search_complete': self.snap_complete and not self.exhausted
                                                 and len(matches)<=self.max_facts,
                    'search_complete': False,
                    'absence_based': False})
            if matches:
                resolved, basis, learning = matches[0]
                result = self.topic(node, resolved, selector)
                result['cognition'].update(target=encode(target), resolved_target=encode(resolved),
                    resolution_trace=self.world.explain_trace(basis),
                    resolution_dependencies=list(learning))
                if resolved in resolutions:
                    from .lexical_reconciliation import annotate_answer
                    selected=resolutions[resolved]
                    result['cognition']['lexical_resolution']=selected
                    interpreted=atom(node.predicate,**{**dict(node.roles),'object':resolved})
                    annotate_answer(result,node,interpreted,[selected])
                if learning:result['query_learning']=sorted(set(result.get('query_learning',()))|set(learning))
                return result
        if target.sort == 'operation':
            from .reflection import inspect_operation
            return inspect_operation(self,node,target,selector)
        self.snapshot()
        candidates = self.index.get(target, ())
        rows = []
        for candidate in candidates[:self.max_facts]:
            row = self.fact(candidate)
            if row is None:
                break
            if row['premise_derivation_valid']:
                rows.append(row)
        truncated = len(candidates) > len(rows)
        supported = [row for row in rows if row['status'] == 'supported']
        disputed = [row for row in rows if row['status'] == 'conflict']
        from .reference_identity import issues_for
        reference_issues=issues_for(self.world,target,self.at)
        gaps = [*self.gaps.get(target, []), *reference_issues]
        complete = (self.snap_complete and not self.exhausted and not truncated and
                    all(row['dependency_check_complete'] for row in rows))
        status = ('supported' if supported else 'conflict' if disputed else
                  'denied' if complete and not gaps else 'unknown')
        state = ('partial' if supported and (disputed or gaps or not complete) else
                 'known' if supported else 'conflicted' if disputed else
                 'unfamiliar' if complete and not gaps else 'unresolved')
        receipt = {'operation': node.predicate, 'target': encode(target),
                   'state': state, 'facts': rows, 'fact_count': len(rows),
                   'facts_truncated': truncated, 'mentions': target in self.mentions,
                   'open_dependencies': gaps, 'search_complete': complete,
                   'absence_based': not rows and status == 'denied'}
        encountered=self.encounters.get(target,())
        receipt['encounters']=[{'meaning':encode(root.node),'source_root':root.id,
            'projection':self.provenance.get(root.id,{}),
            'trace':self.world.explain_trace(self.provenance.get(root.id,{}).get('dependencies',()))}
            for root in encountered[:self.max_facts]]
        receipt['encounters_truncated']=len(encountered)>self.max_facts
        from .reflection import lexical_bindings
        receipt['lexical_bindings']=lexical_bindings(self.world,target)
        receipt['task_competence_assessed']=False
        if reference_issues:receipt['reference_issues']=reference_issues
        bindings = []
        if isinstance(selector, Var):
            bindings = [{selector.name: row['meaning']} for row in supported]
            if not bindings and status == 'denied':
                status = 'unknown'
        elif selector is not None:
            selected = next((row for row in rows if decode(row['meaning']) == selector), None)
            status = selected['status'] if selected else 'unknown'
            rows = [selected] if selected else []
        answer = self.answer(node, status, receipt, bindings=bindings, rows=rows)
        if isinstance(selector, Var):
            answer['binding_results'] = [
                {'binding': {selector.name: row['meaning']}, 'status': row['status'],
                 'query': encode(atom(node.predicate, **{
                     **dict(node.roles), 'content': decode(row['meaning'])})),
                 'opposite_check_complete': row['dependency_check_complete'],
                 'positive_roots': list(row['projection']), 'negative_roots': [],
                 'projection': row['projection'], 'trace': row['trace']}
                for row in supported]
        return answer

    def inventory(self, node, selector):
        self.snapshot()
        from .reasoning import _compatible_sort
        targets = [ref for ref in self.index if
                   ref.sort in {'kind', 'entity', 'agent', 'operation'} and
                   _compatible_sort(selector.sort, ref)]
        bindings = []
        rows = []
        summaries = []
        for target in targets[:self.max_facts]:
            if self.exhausted:
                break
            report = self.topic(node, target)
            if report['status'] != 'supported':
                continue
            bindings.append({selector.name: encode(target)})
            summaries.append({'target': encode(target), 'state': report['cognition']['state']})
            rows.extend(report['cognition']['facts'])
        complete = self.snap_complete and not self.exhausted and len(targets) <= self.max_facts
        receipt = {'operation': node.predicate, 'target': encode(selector),
                   'state': 'partial' if bindings else 'unresolved',
                   'topics': summaries, 'facts': [], 'search_complete': complete,
                   'facts_truncated': not complete, 'open_dependencies': []}
        return self.answer(node, 'supported' if bindings else 'unknown', receipt,
                           bindings=bindings, rows=rows)

    def proposition(self, node, target, depth):
        if isinstance(target, Var):
            return self.answer(node, 'unknown', {'operation': node.predicate,
                'target': encode(target), 'state': 'unresolved',
                'reason': 'proposition_selector_requires_topic', 'search_complete': False})
        # A nested inspection consumes this same recursion/work budget. Other
        # propositions use the actual evaluator, including native computation.
        content = _plain_content(target)
        inner = self.run(content, depth + 1) if _direct(self.world, content) else self.ordinary(content)
        status = inner['status']
        content_complete = inner.get('native_complete', inner.get('complete', False))
        conflicts = inner.get('dependency_conflicts', ())
        if status == 'supported' and conflicts:
            status = 'conflict'
        state = ('partial' if status == 'supported' and (not content_complete or not self.snap_complete) else
                 'known' if status == 'supported' else 'conflicted' if status == 'conflict'
                 else 'unfamiliar' if status == 'denied' else 'unresolved')
        receipt = {'operation': node.predicate, 'target': encode(target),
                   'state': state, 'content_status': inner['status'],
                   'content_answer': inner, 'facts': [],
                   'open_dependencies': inner.get('coverage', {}).get('blocking', []),
                   'search_complete': bool(content_complete and self.snap_complete and not self.exhausted),
                   'absence_based': inner.get('cognition', {}).get('absence_based', False)}
        if content != target:
            receipt['evaluated_content'] = encode(content)
        # Failed proof search is not proof that the system has no knowledge.
        # Negative content, when present, is independently retained below.
        row = {key: inner.get(key, default) for key, default in (
            ('projection', {}), ('trace', {}), ('premise_derivation_valid', inner.get('proof_verified', False)),
            ('dependency_check_complete', True), ('dependency_conflicts', []),
            ('query_learning', ())) }
        return self.answer(node, status, receipt, rows=[row],
                           inspection=not self.exhausted and inner.get('inspection_verified', True))

    def competence(self, node, target, depth):
        """Assess one implemented question-answering task, retaining its result.

        A justified No is as answerable as a justified Yes. A clean WH witness
        is useful even when enumeration remains partial. This observer makes
        no claim about general understanding or arbitrary program competence.
        """
        from .grounding import atoms
        from .reasoning import free_vars
        if isinstance(target,Var) or any(part.predicate.startswith('unresolved_')
                                         for part in atoms(target)):
            return self.answer(node,'unknown',{'operation':node.predicate,
                'target':encode(target),'state':'unresolved','task':'answer_question',
                'task_competence_assessed':True,'reason':'task_construction_unresolved',
                'search_complete':False,'absence_based':False})
        content=_plain_content(target)
        inner=self.run(content,depth+1) if _direct(self.world,content) else self.ordinary(content)
        verified=bool(inner.get('premise_derivation_valid',inner.get('proof_verified',False))
                      or inner.get('inspection_verified',False))
        complete=bool(inner.get('native_complete',inner.get('complete',False))
                      and inner.get('dependency_check_complete',True)
                      and self.snap_complete and not self.exhausted)
        conflict=bool(inner.get('dependency_conflicts') or inner['status']=='conflict')
        bindings=inner.get('bindings',[])
        usable=inner['status'] in {'supported','denied'} and verified and not conflict
        blockers=inner.get('coverage',{}).get('blocking',[]) or inner.get('gaps',[])
        # Retain the evaluator's search coordinate separately from success;
        # unresolved construction or unfinished reading never becomes failure.
        searched=bool(inner.get('native_complete',inner.get('complete',False))
                      and inner.get('dependency_check_complete',True)
                      and self.snap_complete and not self.exhausted and not blockers)
        partial=[row for row in inner.get('partial_consequences',())
                 if row.get('premise_derivation_valid') and not row.get('dependency_conflicts')]
        body=content.args[0] if isinstance(content,Form) and content.op=='question' else content
        if not usable and not conflict and isinstance(body,Form) and body.op=='and':
            # Each requested conjunct is an explicit subtask. Preserve a
            # justified answer to that subtask without claiming the whole
            # conjunction, inventing its missing operand, or flattening scope.
            for child in body.args[:min(self.max_facts,8)]:
                if not self.spend():break
                part=self.run(child,depth+1) if _direct(self.world,child) else self.ordinary(child)
                if (part['status'] in {'supported','denied'}
                        and (part.get('premise_derivation_valid',part.get('proof_verified',False))
                             or part.get('inspection_verified',False))
                        and not part.get('dependency_conflicts')):
                    partial.append({**part,'relation_to_goal':'requested_conjunct'})
        # An unanswered task remains open. A successful bounded search does
        # not establish that no answer could be learned or constructed later.
        status='supported' if usable else 'conflict' if conflict else 'unknown'
        state=('competent' if usable and complete else 'partial' if usable else
               'conflicted' if conflict else 'partial' if partial else 'unresolved')
        answer_kind=('bindings' if free_vars(content) and bindings else
                     'positive' if inner['status']=='supported' else
                     'negative' if inner['status']=='denied' else None)
        receipt={'operation':node.predicate,'target':encode(target),'state':state,
                 'task':'answer_question','task_competence_assessed':True,
                 'task_is_general_mastery':False,'content_status':inner['status'],
                 'content_answer':inner,'answer_kind':answer_kind,
                 'task_result':'answered' if usable else 'conflicted' if conflict else
                               'partially_answered' if partial else 'unanswered',
                 'partial_answers':partial,'can_supply_supported_answer':usable,
                 'can_supply_partial_answer':bool(partial or usable and not complete),
                 'decisive':bool(usable and complete),'answer_is_exhaustive':False,
                 'facts':[],'open_dependencies':blockers,
                 'search_complete':complete if usable else searched,
                 'absence_based':False}
        if not usable and not conflict:receipt['reason']='no_supported_answer_in_current_snapshot'
        result=self.answer(node,status,receipt,bindings=bindings if usable else (),rows=[inner,*partial],
                           inspection=not self.exhausted and inner.get('inspection_verified',True))
        result['binding_results']=inner.get('binding_results',[]) if usable else []
        return result

    def run(self, node, depth=0):
        if depth > self.max_depth or node in self.stack or not self.spend():
            return self.answer(node, 'unknown', {'operation': 'inspect',
                'state': 'unresolved', 'reason': 'cognitive_recursion_budget',
                'search_complete': False}, inspection=False)
        self.stack.add(node)
        try:
            if isinstance(node, Form):
                if node.op in {'question', 'not'}:
                    if node.op == 'not':
                        from .reasoning import free_vars
                        if free_vars(node.args[0]):
                            return self.answer(node, 'unknown', {
                                'operation': 'knowledge', 'state': 'unresolved',
                                'reason': 'negative_knowledge_inventory_unbounded',
                                'facts': [], 'search_complete': False})
                    inner = self.run(node.args[0], depth + 1)
                    answer = dict(inner)
                    answer['query'] = encode(node)
                    if node.op == 'not':
                        answer['status'] = {'supported': 'denied', 'denied': 'supported'}.get(
                            inner['status'], inner['status'])
                        answer['cognition'] = {**inner['cognition'], 'negated': not inner['cognition'].get('negated', False)}
                    return answer
                if node.op in OBSERVATION_FORMS:
                    child = node.args[0]
                    problem = literal_problem(child)
                    spec = OPERATIONS.get(child.predicate)
                    if spec is None:problem='native_epistemic_assessment_not_implemented'
                    return self.answer(node, 'unknown' if problem else 'supported', {
                        'operation': child.predicate, 'target': encode(dict(child.roles).get('object')),
                        'state': 'unresolved' if problem else 'available',
                        'capability': spec.mode if spec else None, 'reason': problem,
                        'capability_is_mastery': False, 'facts': [], 'search_complete': not problem})
                if node.op in {'and', 'or'}:
                    answers = [self.run(child, depth + 1) if _direct(self.world, child)
                               else self.ordinary(child) for child in node.args]
                    positive = [a['status'] in {'supported', 'conflict'} for a in answers]
                    negative = [a['status'] in {'denied', 'conflict'} for a in answers]
                    yes = all(positive) if node.op == 'and' else any(positive)
                    no = any(negative) if node.op == 'and' else all(negative)
                    status = 'conflict' if yes and no else 'supported' if yes else 'denied' if no else 'unknown'
                    absence = [a.get('cognition', {}).get('absence_based', False) for a in answers]
                    positive_absence = (any(absence) if node.op == 'and' else
                                        all(a for a, supported in zip(absence, positive) if supported))
                    negative_absence = (all(a for a, denied in zip(absence, negative) if denied)
                                        if node.op == 'and' else any(absence))
                    return self.answer(node, status, {'operation': node.op, 'state': status,
                        'operands': answers, 'facts': [],
                        'absence_based': bool(yes and positive_absence or no and negative_absence),
                        'search_complete': all(
                            a.get('native_complete', a.get('complete', False)) for a in answers)}, rows=answers)
            if isinstance(node,Atom) and node.predicate not in OPERATIONS:
                return self.answer(node,'unknown',{'operation':node.predicate,
                    'target':encode(dict(node.roles).get('object')),'state':'unresolved',
                    'reason':'native_epistemic_assessment_not_implemented',
                    'facts':[],'search_complete':False,'task_competence_assessed':False})
            problem = literal_problem(node)
            if problem:
                return self.answer(node, 'unknown', {'operation': node.predicate,
                    'state': 'unresolved', 'reason': problem, 'search_complete': False}, inspection=False)
            roles = dict(node.roles)
            if node.predicate == 'know_that':
                return self.proposition(node, roles['content'], depth)
            if node.predicate == 'can_answer':
                return self.competence(node,roles['content'],depth)
            if node.predicate == 'sense_state':
                from .native_extensions import inspect_state
                return inspect_state(self,node,roles['content'])
            if node.predicate == 'learn':
                return self.answer(node, 'unknown', {'operation': 'learn',
                    'target': encode(roles['object']), 'state': 'unresolved',
                    'reason': 'learning_requires_native_transition', 'search_complete': True})
            if isinstance(roles['object'], Var):
                return self.inventory(node, roles['object'])
            return self.topic(node, roles['object'], roles.get('content'))
        finally:
            self.stack.remove(node)

    def ordinary(self,node):
        if self.frozen is None:return self.world.ask(node,at=self.at)
        self.snapshot()
        from .computation import query_value
        from .relational import owned_numeric_index,owned_numeric_input
        owned=None
        def resolve(operand):
            nonlocal owned
            if owned is None:owned=owned_numeric_index(self.roots,2048)
            if owned is None:return None
            return owned_numeric_input(self.world,operand,owned.get(operand,()),
                                       self.provenance,self.at)
        computed=query_value(node,resolve_owned=resolve)
        if computed is not None:
            from .model import Root
            from .reasoning import Reasoner
            results,receipt=computed
            roots=[Root('frozen_computation:'+str(i),self.world.source,
                        'Pure typed computation',result) for i,result in enumerate(results)]
            reasoner=Reasoner(roots,runtime_self=self.world.self_ref,
                              runtime_epistemic=epistemic_predicates(self.world))
            result=reasoner.query(node)
            deps=tuple(dict.fromkeys(t for item in receipt.get('inputs',())
                                     for t in item['dependencies']))
            return {'status':result.status,'query':encode(node),
                'bindings':result.bindings,'binding_results':result.binding_results,
                'native_complete':result.complete and result.status!='unknown',
                'complete':result.complete and result.status!='unknown',
                'proof_verified':bool(result.proof) and all(reasoner.verify(p) for p in result.proof),
                'projection':{r.id:{'rule':'native_value_computation','dependencies':deps}
                              for r in roots},'trace':self.world.explain_trace(deps),
                'coverage':{'blocking':[],'irrelevant':[]},'computation':receipt}
        row=self.fact(node)
        if row is None:return {'status':'unknown','complete':False}
        return {**row,'query':encode(node),'complete':row['native_complete'],
                'proof_verified':row['premise_derivation_valid'] and not row.get('interpretation_dependent',False)}


def query_knowledge(world, node, *, at=None, max_work=4096, max_facts=24, max_depth=8):
    """Inspect direct self-owned goals; return None for source descriptions.

    Calls under quotation, report, condition, past or request never dispatch.
    A query cannot execute learning, create an entity, or change any meaning.
    The explicit transition interface in Engine owns acquisition requests.
    """
    if not _direct(world, node):
        return None
    if (type(max_work) is not int or not 1 <= max_work <= 65536 or
            type(max_facts) is not int or not 1 <= max_facts <= 256 or
            type(max_depth) is not int or not 1 <= max_depth <= 32):
        raise ValueError('invalid_cognitive_budget')
    return _Inspection(world, at, max_work, max_facts, max_depth).run(node)
