"""Bounded joint binding of native meaning holes. Scores order search, never certify it."""
from dataclasses import dataclass
from hashlib import sha256
import json
from .model import Atom, Form, Ref, Var, encode
from .reasoning import substitute, free_vars, semantic_key


def digest(value):
    return sha256(json.dumps(encode(value), sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True)
class Domain:
    variable: Var
    label: str
    expected: str
    candidates: tuple  # (identity, retrieval score, type compatibility)


def atoms(node):
    if isinstance(node, Atom):
        yield node
        for _, v in node.roles:
            yield from atoms(v)
    elif isinstance(node, Form):
        for child in node.args:
            yield from atoms(child)
        yield from atoms(node.domain)


def blocking_gap(exc):
    """Do not turn an incomplete search, conflict, or unresolved binding into
    a disposable lexical hole. A wrapped failure retains its blockers."""
    return (str(exc) in {'ambiguous_reference','binding_budget','incompatible_bindings',
                         'clause_meaning_ambiguous','composition_depth','token_budget',
                         'nominal_candidate_budget','native_identity_ambiguous',
                         'native_roles_ambiguous','native_scope_boundary','native_join_ambiguous'}
            or exc.detail.get('resolution_status') in {'ambiguous','exhausted'}
            or any(blocking_gap(cause) for cause in getattr(exc,'causes',())))


def construct_operand(world, tokens, decode_operand, owner, role, *, no_witness=False, recover=None):
    """Close an explicitly owned semantic operand, not an entire source.

    Both adapters use this transaction. The caller establishes the scope
    boundary; no substring search, truth inference or effects occur here.
    A failed operand retains exact surface ownership and no trial mutations.
    """
    from .world import Gap
    from .reading import open_attachment
    before=world.fork()
    try:
        node,occ=decode_operand(tokens,owner)
        if no_witness and set(world.entities)!=set(before.entities):raise Gap('scoped_witness_unresolved')
        return node,occ
    except Gap as exc:
        world.__dict__.update(before.__dict__)
        if blocking_gap(exc) or recover is not None and not recover(exc):raise
        return open_attachment(owner,tokens,role+':'+str(exc)),False


def construct_scoped_operand(world,tokens,decode_operand,owner,role,*,recover=None):
    """Decode one alternative without exporting its witnesses or context.

    Existing individuals retain identity. New source-owned individuals become
    lexical existential binders inside this operand; their source nominal
    domain stays inside the same scope. Role requirements never supply a type.
    The complete world transaction is restored even on failure, including
    focus, classifications, state, learned bindings and local reference holes.
    """
    from copy import deepcopy
    from .world import Gap
    from .reading import open_attachment
    before=world.fork()
    # World.fork structurally shares its ordinarily immutable seed. A scoped
    # decoder must not export a lexical/taxonomic mutation through that share.
    world.seed=deepcopy(world.seed)
    def local(tokens,owner):
        node,occurrence=decode_operand(tokens,owner)
        domains={**getattr(world,'_decode_open_domains',{}),**world.holes}
        inherited={**getattr(before,'_decode_open_domains',{}),**before.holes}
        if any(v in domains and domains[v]!=inherited.get(v) for v in free_vars(node)):
            # An ambiguous reference domain is not an existential witness.
            # Keep this operand open without authenticating a selected member.
            raise Gap('scoped_reference_unresolved')
        values=[]
        def collect(value):
            if isinstance(value,(Ref,Var)):values.append(value)
            elif isinstance(value,Atom):
                for _,term in value.roles:collect(term)
            elif isinstance(value,Form):
                if value.var is not None:values.append(value.var)
                for child in value.args:collect(child)
                collect(value.domain)
        collect(node)
        new=sorted({v for v in values if isinstance(v,Ref) and v in world.entities and v not in before.entities},key=lambda v:v.name)
        if len(new)>16:raise Gap('scoped_entity_budget',{'resolution_status':'exhausted'})
        used={v.name for v in values if isinstance(v,Var)}
        stem='@scope:'+digest([world.input_id,role,[str(t) for t in tokens]])[:16]
        mapping={};binders=[]
        for index,ref in enumerate(new):
            name=stem+':'+str(index)
            while name in used:name+=':'
            used.add(name);variable=Var(name,'entity');mapping[ref]=variable
            ent=world.entities[ref];introduction=world.claims.get(ent.introduction)
            declaration=introduction[0] if introduction and not introduction[1] else None
            fields=dict(declaration.roles) if isinstance(declaration,Atom) and declaration.predicate=='isa' else {}
            nominal=fields.get('kind') if fields.get('subject')==ref else None
            trace=world.traces.get(ent.introduction)
            if (not ent.provisional and trace is not None and trace.rule=='introduce_entity'
                    and isinstance(nominal,Ref) and nominal.sort=='kind' and nominal.name==ent.kind):
                domain=nominal
            else:
                # Retain the unresolved label and original operand boundary;
                # neither the label nor a frame's expected kind is a type fact.
                domain=open_attachment(variable,tokens,'scoped_nominal_identity',label=ent.label)
            binders.append((variable,domain))
        def replace(value):
            if isinstance(value,Ref):return mapping.get(value,value)
            if isinstance(value,Atom):return Atom(value.predicate,tuple((k,replace(v)) for k,v in value.roles))
            if isinstance(value,Form):return Form(value.op,tuple(replace(v) for v in value.args),value.var,replace(value.domain))
            return value
        result=replace(node)
        if occurrence:result=Form('past',(result,))
        for variable,domain in reversed(binders):result=Form('exists',(result,),variable,domain)
        return result,False
    try:
        return construct_operand(world,tokens,local,owner,role,recover=recover)
    finally:
        world.__dict__.clear();world.__dict__.update(before.__dict__)


def select_interpretation(world, candidates, errors, *, missing, ambiguous, collect_failures=False, source_text=None, retain_clause=False):
    """Commit one complete semantic alternative, independently of attempt order.

    Candidates are (meaning, occurrence, speculative_world). A failed branch
    cannot preempt a valid one; unresolved identity/search alternatives cannot
    be silently discarded. The same gate serves force, clause and valency.
    Diagnostic observations survive outside these semantic transactions.
    """
    from .world import Gap
    pending=[e for e in errors if blocking_gap(e)]
    if pending:
        exhausted=lambda e: (e.detail.get('resolution_status')=='exhausted' or str(e) in {'binding_budget','nominal_candidate_budget','composition_depth','token_budget'}) and e.detail.get('resolution_status')!='ambiguous'
        if (retain_clause and source_text is not None and getattr(world,'active_reading',False)
                and not world.chronological and all(exhausted(e) for e in pending)
                and len(candidates)==1):
            node,occurrence,trial=candidates[0]
            if (not occurrence and not free_vars(node) and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(node))
                    and trial.entities==world.entities and trial.claims==world.claims and trial.history==world.history
                    and trial.events==world.events and getattr(trial,'active_decisions',{})==getattr(world,'active_decisions',{}) and trial.seed==world.seed
                    and constraints(world,node)):
                from .model import atom
                return atom('unresolved_fragment',surface=source_text,reason='native_search_pending',content=node,
                            blocker=str(pending[0])),False
        raise pending[0]
    if not candidates:
        # Keep an actual incompatible native participant visible rather than
        # reporting a generic parse failure from a different rejected branch.
        conflicts=[e for e in errors if str(e).startswith('literal_kind_mismatch:') and 'frame' in e.detail]
        if conflicts and len({digest(e.detail) for e in conflicts})==1:raise conflicts[0]
        if collect_failures and len(errors)>1:
            failure=Gap(missing,{'rejected_alternatives':[
                {'reason':str(e),'detail':e.detail} for e in errors]})
            failure.causes=tuple(errors)
            raise failure
        raise errors[0] if errors else Gap(missing)
    keys={(semantic_key(node),occurrence) for node,occurrence,_ in candidates}
    def commitments(trial):
        # Trace provenance and clock phases affect proof/current-state meaning.
        # Compare the entire semantic world, excluding diagnostic observations.
        return {k:(frozenset(v) if k=='interpretation_refs' else v)
                for k,v in trial.__dict__.items()
<<<<<<< HEAD:nucleus/grounding.py
<<<<<<< HEAD:nucleus/grounding.py
                if (k=='_decode_open_domains' or not k.startswith(('decoding_','_decode_','_derived_'))) and k not in {'diagnostics','trace_limit'}}
=======
                if not k.startswith(('decoding_','_decode_','_derived_')) and k not in {'diagnostics','trace_limit'}}
>>>>>>> c9bcd094 (Integrate Milestone 44 with source-backed tentative meanings):cemm_grounded/grounding.py
=======
                if (k=='_decode_open_domains' or not k.startswith(('decoding_','_decode_','_derived_'))) and k not in {'diagnostics','trace_limit'}}
>>>>>>> 65b85a17 (Integrate Milestone 51 and ground open predicates, motion endpoints and qualified definitions):cemm_grounded/grounding.py
    first=commitments(candidates[0][2])
    def same(trial):
        other=commitments(trial)
        return first.keys()==other.keys() and all(first[k] is other[k] or first[k]==other[k] for k in first)
    equivalent=all(same(trial) for _,_,trial in candidates[1:])
    if len(keys)!=1 or not equivalent:
        # Agreement of proposition trees is not agreement of participant
        # bindings or world effects. Only project closed, non-occurrence
        # alternatives with identical speculative semantic commitments.
        if source_text is not None and equivalent and len(candidates)>1 and not any(o for _,o,_ in candidates):
            from .language import unresolved
            from .situations import common_projections
            from .model import atom
            nodes=tuple(n for n,_,_ in candidates)
            if all(not unresolved(n) and not free_vars(n) and constraints(world,n)
                   and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n)) for n in nodes):
                common=common_projections(nodes)
                if common:
                    remainder=atom('unresolved_fragment',surface=source_text,reason='interpretation_alternatives',content=Form('or',nodes))
                    world.__dict__.update(candidates[0][2].__dict__)
                    return Form('and',tuple(common)+(remainder,)),False
        # Preserve the actual decoded alternatives, not a new parse. Only a
        # descriptive clause or explicitly owned child with conceptual participants
        # can use this transaction-free representation. None of the speculative
        # trial commitments (including role expectations) are exported.
        if retain_clause and source_text is not None and getattr(world,'active_reading',False) and not world.chronological:
            from .concepts import open_action_parts
            from .model import atom
            nodes=tuple(dict.fromkeys(n for n,o,_ in candidates))
            if 1<len(nodes)<=16 and all(not o and open_action_parts(n) is not None
                    and t.entities==world.entities and t.claims==world.claims
                    and t.history==world.history and t.events==world.events
                    and t.active_decisions==world.active_decisions and t.seed==world.seed
                    for n,o,t in candidates):
                return atom('unresolved_fragment',surface=source_text,
                            reason='native_clause_alternatives',content=Form('or',nodes)),False
        raise Gap(ambiguous,{'alternatives':[{'meaning':encode(n),'occurrence':o}
                                           for n,o,_ in candidates],
                             'commitments_equivalent':equivalent,
                             'resolution_status':'ambiguous'})
    node,occurrence,trial=candidates[0]
    world.__dict__.update(trial.__dict__)
    return node,occurrence


def conceptual_operand(world, value, depth=0):
    """Follow native bearer contracts; an Atom is not inherently generic.

    A property/description of an actual entity keeps that entity's scope.
    This policy controls witness creation, not whether a claim is true.
    """
    if depth>16:return False
    if isinstance(value,Ref):return value.sort=='kind'
    if not isinstance(value,Atom):return False
    from .nominals import is_pending, pending_compatibility
    if is_pending(value):return pending_compatibility(value,'entity') is None
    from .relational import contract
    spec=contract(world,value) or {};roles=dict(value.roles)
    bearer=spec.get('returns_from') or spec.get('complement')
    if bearer:return conceptual_operand(world,roles.get(bearer),depth+1)
    if spec.get('member_domain'):
        body=roles.get(spec['member_domain'])
        return isinstance(body,Form) and all(isinstance(m,Atom) and
            conceptual_operand(world,dict(m.roles).get('subject'),depth+1) for m in body.args)
    return False


def condition_bearer(condition):
    """The bearer of a state condition, irrespective of surface syntax.

    Unknown properties retain their bearer. An arbitrary proposition is not a
    state condition; query variables do not certify a bearer.
    """
    if isinstance(condition,Form) and condition.op=='not':return condition_bearer(condition.args[0])
    if isinstance(condition,Form) and condition.op in {'and','or'}:
        bearers={condition_bearer(child) for child in condition.args}
        return next(iter(bearers)) if len(bearers)==1 else None
    if isinstance(condition,Atom) and condition.predicate in {'state','unresolved_property','isa','in','has'}:
        return dict(condition.roles).get('subject')
    return None


def compose_result(world, relation, controller, patient, condition, *, causal=False):
    """Bind an explicit patient and condition to native frame contracts.

    No source words, execution, lexical guessing or assertion are involved.
    The two semantic operations (acquisition and maintenance) retain the
    same patient identity through nested clauses.
    """
    from .model import atom
    from .world import Gap
    bearer=condition_bearer(condition)
    if bearer!=patient:raise Gap('state_condition_bearer_mismatch')
    if causal:
        effect=compose_result(world,'acquire_state',patient,patient,condition)
        node=atom(relation,subject=controller,effect=effect)
    else:
        spec=world.seed['frames'][relation];patient_role,condition_role=spec['state_complement']
        if patient_role=='subject' and patient!=controller:raise Gap('state_condition_controller_mismatch')
        node=atom(relation,**{'subject':controller,patient_role:patient,condition_role:condition})
    world.check_frame(node)
    if not constraints(world,node):raise Gap('incompatible_result_condition')
    return node


def result_candidates(world,roles):
    """Native, typed candidate meanings for a result-shaped action hole.

    Enumerate declared frame contracts and higher-order operators. A matching
    shape is not an assertion that a new word denotes any of these meanings.
    """
    from .world import Gap
    if set(roles)!={'subject','object','condition'}:return []
    s,o,c=roles['subject'],roles['object'],roles['condition'];out=[]
    for frame,spec in world.seed['frames'].items():
        if spec.get('state_complement')!=['object','condition']:continue
        try:n=compose_result(world,frame,s,o,c)
        except Gap:continue
        out.append({'meaning':encode(n),'definition':spec['forms'][0],'relation':frame})
    for spec in world.seed.get('complement_operators',{}).values():
        if spec['content']!='acquire_state':continue
        try:n=compose_result(world,spec['relation'],s,o,c,causal=True)
        except Gap:continue
        out.append({'meaning':encode(n),'definition':spec['forms'][0],'relation':spec['relation']})
    return out


def scoped_atoms(value, domains):
    if isinstance(value,Atom):
        yield value,domains
        for _,operand in value.roles:yield from scoped_atoms(operand,domains)
    elif isinstance(value,Form):
        local=domains
        if value.var is not None:
            # A lexical binder shadows an outer variable even when its
            # own domain has no directly known kind. Never capture the
            # outer domain through a reused variable name.
            known=value.domain if isinstance(value.domain,Ref) and value.domain.sort=='kind' else None
            local={**domains,value.var:known}
        for child in value.args:yield from scoped_atoms(child,local)
        yield from scoped_atoms(value.domain,local)


def constraints(world, node, *, occurrence=False):
    """Literal sort and declared role-distinctness constraints, even inside scope.
    No entailment from a scoped claim; no closed-world tests on unknown kinds.
    """
    for a,domains in scoped_atoms(node,{}):
        roles = dict(a.roles)
        from .relational import contract, report
<<<<<<< HEAD:nucleus/grounding.py
        if a.predicate=='quotation':
            from .native_contracts import builtin_literal_problem
            if builtin_literal_problem(a):return False
        if contract(world,a) and report(world,a,domains=domains if a.predicate in {'spatial_topology','spatial_order'} else None)[0] is False:return False
=======
        if contract(world,a) and report(world,a)[0] is False:return False
        if a.predicate in {'pointed_name','reference_explanation'}:
            from .discourse_reference import valid_contract
            if not valid_contract(a):return False
        if a.predicate == 'measure_constraint':
            from .measurements import operands
            if operands(world, a) is None:
                return False
>>>>>>> 4135b49b (Ground comparative language in native measured relationships):cemm_grounded/grounding.py
        if a.predicate=='designation':
            ref=roles.get('subject')
            if isinstance(ref,Ref) and ref.sort in {'situation','event'}:
                from .situations import situation_source
                if not situation_source(world,ref):return False
        if a.predicate=='state' and isinstance(roles.get('dimension'),str):
            dimension=roles['dimension'];value=roles.get('value')
            spec=world.seed.get('dimensions',{}).get(dimension,{})
            if spec.get('type')=='enum':
                if set(roles)!={'subject','dimension','value'}:return False
                if isinstance(value,Var):
                    if value.sort not in {spec.get('sort'),'value','any'}:return False
                else:
                    from .transitions import state_value
                    from .world import Gap
                    try:state_value(world.seed,dimension,value)
                    except Gap:return False
        spec = world.seed['frames'].get(a.predicate)
        if spec:
            complement=spec.get('state_complement')
            if complement:
                patient,condition=(roles.get(r) for r in complement)
                bearer=condition_bearer(condition)
                # A meaning-valued query variable is an open slot; explicit
                # non-state conditions cannot silently bind a different entity.
                if not isinstance(condition,Var) and (bearer is None or not isinstance(patient,Var) and not isinstance(bearer,Var) and bearer!=patient):return False
            from .transitions import role_shape, role_types
            if not role_shape(spec,roles):
                return False
            for role, kind in role_types(spec).items():
                if role not in roles:continue
                constant=spec.get('constant_roles',{}).get(role)
                if constant and not isinstance(roles[role],Var):
                    value=roles[role]
                    if not isinstance(value,Ref) or value.sort!=constant['sort'] or value.name not in constant['values']:return False
                value = roles[role]
                if isinstance(value,Var):value=domains.get(value)
                if value is not None and world.compatibility(value, kind) is False:
                    return False
            distinct = spec.get('distinct', ())
        elif a.predicate == 'in':
            if set(roles)!={'subject','object'}:return False
            distinct = (('subject', 'object'),)
        else:
            distinct = ()
        for left, right in distinct:
            if left in roles and right in roles and roles[left] == roles[right]:
                return False
    # For an asserted, completed event in an ordered scene, proposed location
    # writes must be compatible with established containment. Never apply this
    # as a physical law to possibilities, quotations or requests.
    if occurrence and world.chronological and isinstance(node,Atom):
        from .transitions import effect_rows
        spec=world.seed['frames'].get(node.predicate,{})
        roles=dict(node.roles)
        overlay={roles[r]:roles[v[1:]] for r,d,v in effect_rows(spec,roles)
                 if d=='location' and isinstance(v,str) and v.startswith('$')
                 and isinstance(roles[r],Ref) and isinstance(roles[v[1:]],Ref)}
        for ref,parent in overlay.items():
            seen={ref}
            while parent is not None:
                if parent in seen:return False
                seen.add(parent)
                if parent in overlay:parent=overlay[parent];continue
                values={v for v,_ in world.values(parent,'location')}
                parent=next(iter(values)) if len(values)==1 else None
    return True


def resolve(world, node, *, limit=512, occurrence=False, final=False):
    """Enumerate compatible complete bindings or retain the typed fragment.
    A budget cutoff is not uniqueness. Query result variables are not holes.
    """
    from .world import Gap
    domains={**getattr(world,'_decode_open_domains',{}),**world.holes}
    holes = [domains[v] for v in free_vars(node) if v in domains]
    if not holes:
        if not constraints(world, node, occurrence=occurrence):
            raise Gap('incompatible_roles')
        return node
    holes.sort(key=lambda d: (len(d.candidates), d.variable.name))
    data = [{'variable': encode(d.variable), 'label': d.label, 'expected': d.expected,
             'domain': [{'ref': encode(r), 'score': s, 'compatible': c,
                         'introduced_by': world.entities[r].introduction,
                         'origin': digest([world.entities[r].label, world.entities[r].kind,
                                           world.traces[world.entities[r].introduction].text])}
                        for r, s, c in d.candidates]} for d in holes]
    fragment = {'meaning': encode(node), 'domains': data, 'input': world.input_id}
    signature = digest(fragment)
    solutions = {}; work = 0; exhausted = False

    def search(i, bindings, current):
        nonlocal work, exhausted
        if i == len(holes):
            solutions.setdefault(semantic_key(current), (current, dict(bindings)))
            return
        d = holes[i]
        for ref, _, _ in d.candidates:
            work += 1
            if work > limit:
                exhausted = True
                return
            candidate = substitute(current, {d.variable: ref})
            if constraints(world, candidate, occurrence=occurrence):
                search(i+1, {**bindings, d.variable.name: ref.name}, candidate)
                if exhausted:
                    return
    search(0, {}, node)
    alternatives = [{'meaning': encode(n), 'bindings': b} for n, b in solutions.values()]
    detail = {**fragment, 'target': signature, 'alternatives': alternatives,
              'work': min(work, limit), 'exhausted': exhausted,
              'resolution_status':'exhausted' if exhausted else 'ambiguous' if len(solutions)>1 else 'resolved' if solutions else 'incompatible',
              'occurrence':occurrence}
<<<<<<< HEAD:nucleus/grounding.py
    active=getattr(world,'active_reading',False) and not world.chronological and not occurrence
    if exhausted and not (active and final and solutions):
        if final:detail['native_root']=True
=======
    if exhausted:
<<<<<<< HEAD:nucleus/grounding.py
>>>>>>> c9bcd094 (Integrate Milestone 44 with source-backed tentative meanings):cemm_grounded/grounding.py
=======
        if final:detail['native_root']=True
>>>>>>> 65b85a17 (Integrate Milestone 51 and ground open predicates, motion endpoints and qualified definitions):cemm_grounded/grounding.py
        raise Gap('binding_budget', detail)
    selected = world.confirmations.get(signature)
    if selected is not None:
        matches = [n for n, b in solutions.values() if b == selected]
        if len(matches) == 1:
            world.interpretation_refs.append('clarification:'+signature)
            return matches[0]
    if active and final and solutions and (len(solutions)>1 or exhausted):
        # Reading may proceed under the highest retrieval-weight binding.
        # The full domain and every explored alternative stay source-owned.
        # Preference never becomes an independent type or identity proof.
        from math import log
        def weight(row):
            _,bindings=row;value=0.
            for d in holes:
                chosen=bindings.get(d.variable.name)
                for r,score,_ in d.candidates:
                    if r.name==chosen:
                        value+=log(max(score,1e-12))
                        if r==world.discourse_focus:value+=0.5
            return value
        ranked=sorted(solutions.values(),key=lambda x:(-weight(x),repr(x[0])))
        # Anticipation is context, not evidence that a referent is correct.
        # Only direct state descriptions and an enumerated reference domain
        # participate. Keep the entire native alternative root if relevant.
        # A unanimous match can break a retrieval tie, never eliminate a
        # candidate or turn a predicted value into an independent observation.
        context=None;prior=ranked[0][0]
        attention=getattr(world,'active_attention',None)
        if attention is not None and not exhausted and len(ranked)<=32:
            context=attention.contextual_forecast(world,tuple(n for n,_ in ranked))
            if context and not any(c['comparisons'] for c in context['comparisons']):context=None
        if context and context['search_complete']:
            matching={digest(c['meaning']) for c in context['comparisons'] if any(e['status']=='matches' for e in c['comparisons'])}
            # Only a tie among equally relevant native bindings is affected.
            tied=[row for row in ranked if abs(weight(row)-weight(ranked[0]))<1e-9]
            winners=[row for row in tied if digest(row[0]) in matching]
            if len(winners)==1:
                chosen=winners[0];ranked=[chosen]+[r for r in ranked if r!=chosen]
        node,bindings=ranked[0]
        world.active_decisions.setdefault(world.input_id,[]).append({
            'kind':'reference','source':world.input_id,'detail':detail,
            'selected':encode(node),'bindings':bindings,
            'scores':[weight(row) for row in ranked],
            'exhausted':exhausted,'status':'preferred_hypothesis'})
        world.interpretation_refs.append('active_reference:'+signature)
        if context is not None:
            decision=world.active_decisions[world.input_id][-1]
            decision.update(anticipatory_context=encode(context),
                            retrieval_preference=encode(prior),
                            status='preferred_reference_at_read',
                            preference_changed=node!=prior,independent_identity=False)
            # Never admit the preferred state as a standalone source report.
            # The disjunction is the actual native meaning still available for
            # reasoning. All alternatives remain, including unmodeled ones.
            return Form('or',tuple(n for n,_ in ranked))
        return node
    if len(solutions) != 1:
        if solutions and getattr(world,'_decode_open_mode',False) and not final:
            # Keep the live domains when the grammar clears local scratch holes.
            world._decode_open_domains={**getattr(world,'_decode_open_domains',{}),**{d.variable:d for d in holes}}
            return node
        if final:detail['native_root']=True
        raise Gap('ambiguous_reference' if solutions else 'incompatible_bindings', detail)
    return next(iter(solutions.values()))[0]


def role_assignments(world, frame, participants, *, order=None, limit=512):
    """Native role closure over a finite multiset of participants.

    Every occurrence is consumed once. Type compatibility and the same native
    constraints used by admission eliminate assignments, never token order or
    a retrieval score. Incomplete search cannot certify uniqueness.
    """
    from .world import Gap
    from .model import atom
    spec=world.seed['frames'].get(frame)
    if not spec or len(participants)!=len(spec['roles']):raise Gap('native_role_arity')
    roles=spec['roles'];choices={r:tuple(i for i,v in enumerate(participants) if world.compatibility(v,k) is not False) for r,k in roles.items()}
    if order is not None:
        if len(order)!=len(roles) or set(order)!=set(roles):raise Gap('native_role_order')
        choices={r:(i,) if i in choices[r] else () for i,r in enumerate(order)}
    solutions={};work=0
    def visit(bindings,used):
        nonlocal work
        if len(bindings)==len(roles):
            node=atom(frame,**{r:participants[i] for r,i in bindings.items()})
            if constraints(world,node):solutions.setdefault(semantic_key(node),node)
            return
        remaining={r:tuple(i for i in choices[r] if i not in used) for r in roles if r not in bindings}
        r=min(remaining,key=lambda k:(len(remaining[k]),k))
        for i in remaining[r]:
            work+=1
            if work>limit:raise Gap('native_role_budget',{'work':limit})
            visit({**bindings,r:i},used|{i})
    visit({},set())
    return tuple(solutions.values())


def contract_action_options(world, roles, *, limit=512):
    """Complete role-shaped candidates from native frame contracts.

    A marked argument is a constraint, not a guessed predicate. Its marker
    can address only roles declared by the language overlay of that frame.
    Exact known operands are preserved, including direction and scope.
    No candidate is admitted or bound to a surface here.
    """
    from .model import atom
    from .transitions import role_shape, role_types
    supplied=dict(roles);attachment=supplied.pop('attachment',None)
    if attachment is not None and (not isinstance(attachment,Atom) or attachment.predicate!='marked_argument'):return None
    options={};work=0
    for frame,spec in world.seed['frames'].items():
        if not spec.get('forms'):continue
        assignments=[supplied]
        if attachment is not None:
            args=dict(attachment.roles);marker=args.get('marker');value=args.get('value')
            markers={role for role,item in spec.get('adjuncts',{}).items() if marker in item.get('markers',())}
            if marker in spec.get('marked_roles',{}):markers.add(spec['marked_roles'][marker])
            pattern=spec.get('pattern',())
            markers.update(pattern[i+1] for i,p in enumerate(pattern[:-1]) if isinstance(p,list) and marker in p and isinstance(pattern[i+1],str))
            assignments=[{**supplied,role:value} for role in sorted(markers) if role not in supplied and value is not None]
        for assignment in assignments:
            work+=1
            if work>limit:return None  # an unfinished search is not a domain
            if not role_shape(spec,assignment):continue
            node=atom(frame,**assignment)
            if not constraints(world,node):continue
            types=role_types(spec)
            known=all(world.compatibility(v,types[r]) is True for r,v in assignment.items())
            options.setdefault(frame,[]).append({'meaning':encode(node),'all_roles_compatible':known})
    return options


def shared_action_options(world):
    """Intersect only hypothetical *shared-sense* domains across sources.

    Different uses may be polysemous. An empty intersection or a single
    surviving frame does not establish a lexical alias. Recompute from the
    current reviewed taxonomy, without changing history or asserting effects.
    """
    from .model import decode
    grouped={};result={}
    for gap in world.gaps:
        if not gap['reason'].startswith('unknown_action:'):continue
        surface=gap['reason'].split(':',1)[1]
        root=decode(gap['detail'].get('meaning'))
        matches={a for a in atoms(root) if a.predicate=='unresolved_action' and dict(a.roles).get('surface')==surface}
        if len(matches)!=1:continue
        roles=dict(next(iter(matches)).roles);roles.pop('surface')
        grouped.setdefault(surface,[]).append((gap,roles))
    for surface,uses in grouped.items():
        if len(uses)>16 or len(uses)==1 and 'attachment' not in uses[0][1]:continue
        domains=[contract_action_options(world,roles) for _,roles in uses]
        if any(d is None for d in domains):continue
        common=set.intersection(*(set(d) for d in domains))
        result[surface]={'assumption':'one shared sense, not established',
            'occurrences':[{'input':gap['input'],'candidate_frames':sorted(domain)} for (gap,_),domain in zip(uses,domains)],
            'common_frames':sorted(common),'options':[{'frame':f,'definition':world.seed['frames'][f]['forms'][0],
                'interpretations':[{'input':gap['input'],'alternatives':domain[f]} for (gap,_),domain in zip(uses,domains)]} for f in sorted(common)]}
    return result


def observed_action_candidates(world, gap):
    """Suggest known effects from adjacent explicit observations, not causal facts.

    Uses the same typed effect interpreter as native events. The positive root
    and immediate before/after observations are required; scope, absent prior
    state, disputed values and intervening events cannot train this hypothesis.
    """
    from .model import decode, atom
    from .transitions import effects,guard_checks,validated_writes,actual_instance
    from .world import Gap
    detail=gap['detail'];node=decode(detail.get('meaning'))
    step=gap['step']
    if not world.chronological or not isinstance(node,Atom) or node.predicate!='unresolved_action' or step<=1 or step>=world.step:return []
    roles=dict(node.roles);roles.pop('surface',None)
    result=[]
    for frame,spec in world.seed['frames'].items():
        if spec.get('stative') or not spec['effects'] or set(roles)!=set(spec['roles']):continue
        if not constraints(world,atom(frame,**roles)):continue
        completed=[s for s in spec['forms'] if s in world.seed['completed_forms']]
        if not completed:continue
        guards=guard_checks(spec,roles,lambda r,d:world.values(r,d,step-1))
        if any(g['status']=='violated' for g in guards):continue
        read=lambda r,d:world.values(r,d,step-1)
        try:
            writes=validated_writes(world.seed,effects(world.seed,spec,roles,read),lambda r:actual_instance(world,r,step-1),read)
        except (Gap,KeyError,TypeError,ValueError):continue
        evidence=[]
        for ref,slot,value,_ in writes:
            before=world.values(ref,slot,step-1);after=world.values(ref,slot,step+1)
            if len({v for v,_ in before})!=1 or len({v for v,_ in after})!=1 or before[0][0]==value or after[0][0]!=value:break
            if not all(world.traces[t].rule=='source_meaning' and world.traces[t].step==step-1 for _,t in before):break
            if not all(world.traces[t].rule=='source_meaning' and world.traces[t].step==step+1 for _,t in after):break
            evidence.append({'entity':encode(ref),'dimension':slot,'before':encode(before[0][0]),'after':encode(value),
                             'before_traces':[t for _,t in before],'after_traces':[t for _,t in after]})
        else:
            if evidence:result.append({'surface':completed[0],'frame':frame,'relation':'effect_match','evidence':'adjacent_state_observations',
                                       'observations':evidence,'guards':guards,'status':'hypothesis','compatible_roles':True,
                                       'candidate_meaning':encode(atom(frame,**roles))})
    return result


def current_state_terms(node):
    """State requirements of a query, excluding quoted/scoped propositions.

    Logical joins, negation and quantification can request current state.
    An action's meaning-valued argument, capability, function, conditional or
    historical statement is queried as a proposition; its content is not an
    additional demand for the corresponding actual present state.
    """
    if isinstance(node,Atom):
        if node.predicate in {'state','in','owner'}:yield node
    elif isinstance(node,Form) and node.op in {'and','or','not','exists','forall'}:
        for child in node.args:yield from current_state_terms(child)
        if node.var is not None:yield from current_state_terms(node.domain)


<<<<<<< HEAD:nucleus/grounding.py
def deferred_gap_keys(answer):
    """Identity of deferred dependencies, not their containing source unit.

    A sentence can contain both an irrelevant attachment and a relevant gap.
    Group unidentifiable gaps conservatively by their source and reason.
    """
    def key(row):return (row['input'],row['gap'],row.get('target'))
    coverage=answer.get('coverage',{})
    return {key(g) for g in coverage.get('irrelevant',[])}-{key(g) for g in coverage.get('blocking',[])}


def gap_key(gap):
    return (gap['input'],gap['reason'],gap.get('detail',{}).get('target'))
=======
def state_proof_start(world, body, projection, trace):
    """Earliest evidence needed for a specific current value in an ordered scene.

    A relative write includes all the earlier values it read, including reads
    for sibling writes in an atomic transition. An absolute observation starts
    a new chain. A query about every containing place also depends on possible
    outer containers beyond the last proven edge.
    """
    if not world.chronological or not isinstance(body,Atom) or not projection or not trace:
        return None
    roles = dict(body.roles)
    subject = world.entities.get(roles.get('subject'))
    if subject is None or subject.provisional:
        return None
    allowed = {
        'count': {'collection_at_time'},
        'state': {'state_at_time','state_exclusion_at_time','functional_enum_exclusion','functional_quantity_conflict'},
        'owner': {'owner'},
        'in': {'location','containment_transitivity'},
    }.get(body.predicate, ())
    if any(p['rule'] not in allowed for p in projection.values()):
        return None
    if body.predicate=='in' and free_vars(body):
        return None
    if body.predicate=='state' and not isinstance(roles.get('dimension'), str):
        return None
    if body.predicate=='count' and not isinstance(roles.get('object'), Ref):
        return None
    if any(str(tag).startswith(('discourse:','provisional:'))
           for receipt in trace.values() for tag in receipt['interpretation']):
        return None
    return min(receipt['step'] for receipt in trace.values())
>>>>>>> 65b85a17 (Integrate Milestone 51 and ground open predicates, motion endpoints and qualified definitions):cemm_grounded/grounding.py


def answer_coverage(world, node, at, projection, trace):
    """Conservative query-local coverage over the bounded state profile.

    Proven state projections and explicitly scoped descriptions can be
    independent of a particular gap. No absence/exhaustiveness claims over
    arbitrary predicates; unknown syntax or role conflicts remain blockers.
    An open lexical hypothesis is not a closed effect set.
    """
    from .model import decode
    from .relational import active_gaps
    gaps=active_gaps(world,at)
    from .concepts import recovered_sources
    settled={tr for tr,_,_,_ in recovered_sources(world,at)}
    result={'blocking':[], 'irrelevant':[]}
    if not gaps:return result
    body=node.args[0] if isinstance(node,Form) and node.op=='not' else node
    proof_start = state_proof_start(world, body, projection, trace)
    roles=dict(body.roles) if isinstance(body,Atom) else {}
    subject=roles.get('subject')
    allowed={'state_at_time','state_exclusion_at_time','functional_enum_exclusion',
             'functional_quantity_conflict','location','containment_transitivity'}
    eligible=(isinstance(body,Atom) and body.predicate in {'state','in'}
              and subject in world.entities and not world.entities[subject].provisional
              and bool(projection) and all(p['rule'] in allowed for p in projection.values())
              and not any(any(str(x).startswith('provisional:') for x in t['interpretation']) for t in trace.values()))
    # Include all addresses used by the proof, including input dependencies of
    # computed effects. For location, also include the final reachable parent:
    # an omitted relocation of that parent could change a where-answer.
    needed={address for address,rows in world.history.items() if any(tr in trace for _,_,tr in rows)}
    from .transitions import state_exclusion
    needed.update((exclusion[0],exclusion[1]) for _,claim,tr in world.assertions if tr in trace
                  for exclusion in [state_exclusion(world.seed,claim)] if exclusion is not None)
    if eligible and body.predicate=='state':needed.add((subject,roles['dimension']))
    if eligible and body.predicate=='in':
        queue=[subject];seen=set()
        while queue:
            ref=queue.pop()
            if ref in seen:continue
            seen.add(ref);needed.add((ref,'location'))
            queue.extend(v for v,_ in world.values(ref,'location',at) if isinstance(v,Ref))
        eligible=all(not world.entities[r].provisional for r in seen if r in world.entities)
    scope_ops={'possible','capable','permitted','obligatory','necessary','future','reported','request','question'}
    for g in gaps:
        reason=None;detail=g['detail'];fragment=decode(detail.get('meaning'))
        # Only an exact, independently admitted positive proposition can
        # disregard an explicit sibling attachment from the same source.
        if (isinstance(node,Atom) and node.predicate in {'count_bound','count','has','isa'} and projection
                and g['reason'] in {'unresolved_fragment:association_member','unresolved_fragment:counted_nominal_attachment','unresolved_fragment:classified_nominal_attachment'}
                and any(t.get('input')==g['input'] and t.get('rule')=='source_meaning' for t in trace.values())):
            from .situations import grounded_subtrees,positive_open_attachments
            from .reasoning import semantic_key
            attachment=decode(detail.get('attachment'))
            def bare(n):
                while isinstance(n,Atom) and n.predicate=='qualified' and set(dict(n.roles))=={'content','occurrence'} and dict(n.roles)['occurrence'] is False:
                    n=dict(n.roles)['content']
                return n
            if attachment in tuple(positive_open_attachments(fragment)) and any(not occ and semantic_key(bare(part))==semantic_key(node) for part,occ in grounded_subtrees(fragment)):
                reason='independent_positive_source_attachment'
        # A positive nominal association mention is a local open operand, not
        # a possible change to every entity in the episode. For a separate
        # explicit positive fact, use its native owner and exact source proof.
        # Do not waive arbitrary clauses, an unresolved identity, an upper
        # count, or a pronoun whose interpretation may depend on the gap.
        if (reason is None and isinstance(node,Atom) and node.predicate in {'isa','has','count_bound','count'}
                and projection and g['reason']=='unresolved_fragment:association_member'
                and subject in world.entities and not world.entities[subject].provisional):
            from .situations import positive_open_attachments
            attachment=decode(detail.get('attachment'))
            if isinstance(attachment,Atom) and attachment in tuple(positive_open_attachments(fragment)):
                owner=dict(attachment.roles).get('subject')
                explicit=any(t.get('rule')=='source_meaning' and world.claims.get(key)==(node,False) for key,t in trace.items())
                stable=not any(any(str(v).startswith(('provisional:','discourse:')) for v in t['interpretation']) for t in trace.values())
                if (owner in world.entities and not world.entities[owner].provisional and explicit and stable
                        and (node.predicate=='isa' or owner!=subject)):
                    reason='independent_nominal_operand'
        if g['reason']=='unknown_effect_outcome':
            # Possible impacts concern current state, not whether an observed
            # action happened, nor the identities/categories of its participants.
            footprint={(decode(row['subject']),row['dimension']) for row in detail['footprint']}
            state_terms=list(current_state_terms(node))
            addresses=set(needed);unbound=False
            for term in state_terms:
                r=dict(term.roles);ref=r.get('subject');slot=r.get('dimension') if term.predicate=='state' else 'location' if term.predicate=='in' else 'owner'
                if isinstance(ref,Ref) and isinstance(slot,str):addresses.add((ref,slot))
                else:unbound=True
            touched={address for address in addresses if address in footprint or (address[0],'*') in footprint}
            if not state_terms and not needed and projection:reason='outcome_not_required_for_reported_fact'
            elif not unbound and not touched:reason='disjoint_possible_effects'
            elif not unbound and projection and touched:
                boundary=(g['step'],detail['phase']);claim=detail['claim']
                def fresh(address):
                    return any(tr in trace and ((world.traces[tr].step,world.traces[tr].phase)>boundary or world.traces[tr].dependencies[:1]==(claim,))
                               for _,tr in world.values(*address,at)+world.exclusions(*address,at))
                if all(fresh(address) for address in touched):reason='later_grounded_state'
        from .nominals import grounded_head
        if detail.get('retained_trace'):
            if detail['retained_trace'] in settled:reason='retained_meaning_grounded_by_source'
        elif grounded_head(world,g,at):reason='head_grounded_by_source'
        from .relational import gap_resolved
        if gap_resolved(world,g,at):reason='relation_grounded_by_source'
        elif g['reason']=='open_relational_grounding' and isinstance(body,Atom) and body.predicate in {'isa','function_action'} and projection:
            # The retained gap concerns the operand of a scoped description,
            # not a classification or an asserted effect.
            reason='descriptive_operand_not_required_for_requested_projection'
        # A repaired fragment may change the antecedent of a later pronoun.
        stable_discourse=not any(t['step']>g['step'] and any(str(x).startswith('discourse:') for x in t['interpretation']) for t in trace.values())
        if stable_discourse and detail.get('possible_location_change') and eligible and body.predicate=='in':
            address=(decode(detail['possible_location_change']['subject']),'location')
            if address not in needed:
                reason='disjoint_possible_location_change'
            elif any(tr in trace and world.traces[tr].step>g['step'] for _,tr in world.values(*address,at)):
                reason='later_grounded_location'
        if g['reason'].startswith(('unresolved_fragment:definition_body:','unresolved_fragment:definition_condition:')) and isinstance(fragment,Atom) and fragment.predicate=='definition' and isinstance(body,Atom) and body.predicate=='isa' and projection:
            reason='definition_body_not_required_for_explicit_classification'
        if isinstance(node,Atom) and node.predicate=='isa' and projection and isinstance(subject,Ref) and subject.sort=='kind':
            # A function is a scoped description, not a condition on the
            # independently asserted category. Require the same source and
            # an explicit positive classification of the requested kind.
            from .situations import grounded_subtrees
            def bare(n):
                while isinstance(n,Atom) and n.predicate=='qualified':n=dict(n.roles)['content']
                return n
            classified=any(isinstance(n,Atom) and n.predicate=='isa' and dict(n.roles).get('subject')==subject for n in (bare(part) for part,_ in grounded_subtrees(fragment)))
            local=any(t.get('input')==g['input'] for t in trace.values())
            scoped_gap=any(a.predicate=='function' and any(c.predicate in {'unresolved_fragment','unresolved_action','unresolved_property'} and dict(c.roles).get('surface')==detail.get('surface') for c in atoms(dict(a.roles).get('content'))) for a in atoms(fragment))
            if classified and local and scoped_gap:reason='function_body_not_required_for_explicit_classification'
        if isinstance(node,Form) and node.op=='request' and isinstance(fragment,Form) and fragment.op=='request' and projection:
            from .situations import grounded_subtrees
            if any(semantic_key(n)==semantic_key(node) for n,_ in grounded_subtrees(fragment)):
                reason='requested_action_independent_of_unresolved_purpose'
        if eligible and stable_discourse:
            if g['reason'].startswith('unknown_action:') and (
                    isinstance(fragment,Form) and fragment.op in scope_ops or
                    isinstance(fragment,Atom) and fragment.predicate in {'goal','inquiry','modal_unspecified'}):
                reason='nonasserting_scope'
            elif g['reason'].startswith(('unresolved_effect_input:','effect_constraint:')) and isinstance(fragment,Atom):
                spec=world.seed['frames'].get(fragment.predicate);r=dict(fragment.roles)
                if spec and set(r)==set(spec['roles']):
                    footprint={(r[role],slot) for role,slot,_ in spec['effects']}
                    if footprint.isdisjoint(needed):reason='disjoint_declared_effects'
            elif (g['reason'].startswith('unknown_action:') and isinstance(fragment,Atom)
                  and fragment.predicate=='unresolved_action' and world.chronological
                  and body.predicate=='state' and not free_vars(node)
                  and world.traces[world.entities[subject].introduction].step<g['step']
                  and all(t['step']>g['step'] and t['rule']=='source_meaning' for t in trace.values())):
                # A later explicit observation of the already identified state
                # supersedes an earlier unknown action, not its historical truth.
                reason='later_direct_state_observation'
        if (reason is None and proof_start is not None and g['step'] < proof_start
                and isinstance(fragment,Atom)
                and ((fragment.predicate=='unresolved_action' and g['reason'].startswith('unknown_action:'))
                     or (fragment.predicate in world.seed['frames']
                         and g['reason'].startswith(('unresolved_effect_input:','effect_constraint:'))))):
            reason = 'state_proof_after_open_action'
        entry={'input':g['input'],'step':g['step'],'gap':g['reason']}
        if detail.get('target'):entry['target']=detail['target']
        if reason:result['irrelevant'].append({**entry,'reason':reason})
        else:result['blocking'].append(entry)
    return result


def modal_context_possible(world):
    from .model import Form
    if not world.chronological:return False
    senses={v for vs in world.seed.get('modal_senses',{}).values() for v in vs}
    has_open=has_anchor=False
    for _,node,_ in world.assertions:
        if isinstance(node,Atom) and node.predicate=='modal_unspecified':has_open=True
        if isinstance(node,Form):
            n=node.args[0] if node.op=='not' else node
            if isinstance(n,Form) and n.op in senses:has_anchor=True
        if has_open and has_anchor:return True
    return False


def modal_context(world, rows, at):
    """Converge explicit native modal readings, not English verb defaults.

    A direct, grounded source reading of the *same action and participants*
    is an anchor, not evidence that an action occurred. Shared ellipsis can
    transfer the selected sense (never polarity) to its other operand. Keep
    competing readings open. The projection is recomputed from active sources,
    so neither a later contradiction nor withdrawal leaves a stale choice.
    """
    if not world.chronological:return []
    from .model import Form
    from .composition import controlled_subject
    from .relational import description_report
    forms=world.seed.get('modal_senses',{});senses={v for vs in forms.values() for v in vs}
    anchors={};groups={};roots=[]
    for node,deps,_ in rows:
        if not deps:continue
        tr=deps[0];source=world.claims.get(tr)
        if not source or source!=(node,False) or world.traces[tr].rule!='source_meaning':continue
        if isinstance(node,Atom) and node.predicate=='modal_unspecified':
            r=dict(node.roles);actor=controlled_subject(r['content'])
            if not isinstance(actor,Ref) or actor not in world.entities or world.entities[actor].provisional:continue
            group=r.get('shared') or (world.traces[tr].input_id,node)
            groups.setdefault(group,{})[tr]=(node,deps)
            continue
        if isinstance(node,Form) and node.op in {'and','contrast'}:roots.append((node,deps));continue
        body=node;scope=None
        if isinstance(body,Form) and body.op=='not':scope='outer';body=body.args[0]
        if not isinstance(body,Form) or body.op not in senses:continue
        sense=body.op;content=body.args[0]
        if isinstance(content,Form) and content.op=='not':
            if scope:continue
            scope='inner';content=content.args[0]
        if not isinstance(content,Atom) or any(a.predicate.startswith('unresolved_') or a.predicate=='modal_unspecified' for a in atoms(content)):continue
        actor=controlled_subject(content)
        if not isinstance(actor,Ref) or actor not in world.entities or world.entities[actor].provisional:continue
        anchors.setdefault(semantic_key(content),{}).setdefault((sense,scope),deps)
    if not anchors or not groups:return []
    out=[];resolved={}
    for members in groups.values():
        options=[];evidence=[];valid=True
        for tr,(node,deps) in members.items():
            r=dict(node.roles);licensed=set(forms.get(r['form'],()))
            candidates={k:v for k,v in anchors.get(semantic_key(r['content']),{}).items() if k[0] in licensed}
            # A contradictory or competing explicit reading cannot select a sense.
            if len(candidates)>1:valid=False;break
            if candidates:
                choice,proof=next(iter(candidates.items()))
                if bool(choice[1])!=bool(r.get('negated')):valid=False;break
                options.append(choice[0]);evidence.extend(proof)
        if not valid or len(set(options))!=1:continue
        sense=options[0]
        for tr,(node,deps) in members.items():
            r=dict(node.roles)
            if sense not in forms.get(r['form'],()):continue
            scope=None
            if r.get('negated'):
                # An ellipsis shares its sense, not the scope of negation.
                matched=anchors.get(semantic_key(r['content']),{})
                choices=[k[1] for k in matched if k[0]==sense and k[1]]
                if len(choices)!=1:continue
                scope=choices[0]
            result=Form(sense,(Form('not',(r['content'],)) if scope=='inner' else r['content'],))
            if scope=='outer':result=Form('not',(result,))
            if description_report(world,result,at)[0] is not True:continue
            support=tuple(dict.fromkeys((*deps,*evidence)))
            out.append((result,support,'contextual_modal_resolution'))
            resolved[(world.traces[tr].input_id,node)]=(result,support)
    # Preserve the original composition root if every modal operand converged.
    for node,deps in roots:
        input_id=world.traces[deps[0]].input_id
        holes={a for a in atoms(node) if a.predicate=='modal_unspecified'}
        if not holes or any((input_id,a) not in resolved for a in holes):continue
        def replace(n):
            if isinstance(n,Atom):
                if (input_id,n) in resolved:return resolved[(input_id,n)][0]
                from .model import atom
                return atom(n.predicate,**{k:replace(v) for k,v in n.roles})
            if isinstance(n,Form):return Form(n.op,tuple(replace(v) for v in n.args),n.var,replace(n.domain))
            return n
        support=tuple(dict.fromkeys((*deps,*(tr for a in sorted(holes,key=repr) for tr in resolved[(input_id,a)][1]))))
        out.append((replace(node),support,'contextual_modal_composition'))
    return out
<<<<<<< HEAD:nucleus/grounding.py


def collection_property_projections(world, node):
    """Native contract: a descriptive measurement of a conjunctive list of
    properties entails measurement of each grounded property. A collective
    operation on physical objects or an alternative list does not distribute.
    Call only for positive non-occurrence matrices; no recursive scope opening.
    The contract is declarative, not inferred from the spelling of the action.
    """
    from .relational import contract, report, property_dimension
    from .model import atom
    if world.chronological or not isinstance(node, Atom):return ()
    spec=world.seed['frames'].get(node.predicate,{})
    roles=dict(node.roles);projections=[]
    for role in spec.get('distributive_property_roles',()):
        v=roles.get(role);schema=contract(world,v) if isinstance(v,Atom) else None
        if not schema or schema.get('member_operator')!='and':continue
        body=dict(v.roles).get(schema['member_domain'])
        if not isinstance(body,Form) or body.op!='and' or not 2<=len(body.args)<=8:continue
        if any(not isinstance(m,Atom) or m.predicate!='member' or set(dict(m.roles))!={'subject'} for m in body.args):continue
        for member in body.args:
            value=dict(member.roles)['subject']
            if property_dimension(world,value) is None:continue
            if isinstance(value,Atom) and report(world,value)[0] is not True:continue
            item=atom(node.predicate,**{**roles,role:value})
            if constraints(world,item):projections.append(item)
    return tuple(dict.fromkeys(projections))
=======
>>>>>>> 0616a01f (Integrate Milestones 52–55 and preserve the sources of learned meanings):cemm_grounded/grounding.py
