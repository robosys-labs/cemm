"""Experimental connected native meaning search; never an admission mechanism.

A structural provider supplies alternatives with source ownership. A bounded
search carries sparse state deltas across ordered semantic roots. No hypothesis
is evidence for itself. Only a selected graph is materialized in a disposable
native world and audited. A winner is not a verified source interpretation.
"""
from dataclasses import dataclass
from .model import Atom,Form,Ref,Number,atom,encode
from .grounding import atoms,constraints
from .reasoning import semantic_key,WorkLimit
from .transitions import (actual_instance,instance_frame,guard_checks,effects,
                          validated_writes,possible_changes,state_rows)
from .world import Gap
from .audit import verify_transitions
from .meaning_search import search,SCOPE,MARKERS,PUNCT,JOIN,surface_evidence
from .reading import split_units

@dataclass(frozen=True)
class Choice:
    node: Atom|Form
    occurrence: bool
    score: float
    lexical: bool=True
    source: str=''
    selected: tuple=()
    deferred: tuple=()
    scope_open: bool=False
    sense: str=''
    bindings: tuple=()
    anchors: tuple=()
    # Empty for ordinary candidates; otherwise exact preceding source paths
    # on which the native continuation was decoded. Never a learned fact.
    context_paths: tuple=()
    # A later scoped description refers to this earlier source unit, not to
    # a global kind. The dependent root remains a distinct source clause.
    description_parent: int|None=None
    # Exact source mentions consumed by the native adapter. These are
    # interpretation dependencies, never additional observations.
    binding_spans: tuple=()
    reference_dependencies: tuple=()
    generic_participants: tuple=()
    reference_domains: tuple=()


def _qualified_source_content(node):
    """Validate a descriptive qualifier for participant ownership only."""
    if not isinstance(node,Atom) or node.predicate!='qualified':return None
    roles=dict(node.roles)
    if (not {'content','occurrence'}<=roles.keys() or not roles.keys()<={'content','occurrence','time','place'}
            or roles['occurrence'] is not False or not isinstance(roles['content'],(Atom,Form))
            or 'time' in roles and not isinstance(roles['time'],(Number,Ref))
            or 'place' in roles and not isinstance(roles['place'],Ref)):return None
    return roles['content']


def mention_refs(choice):
    """Discourse candidates, not type assertions. Keep positive matrix roles.

    A classification's parent is a category description, not a second
    situated referent. A past qualification changes assertion time, not
    the identity of the mentioned participants. Never project mentions through alternative/negative
    or attributed scope; that requires a different discourse context.
    """
    if choice.anchors:return choice.anchors
    if choice.scope_open:return ()
    def collect(node):
        if isinstance(node,Form) and node.op in {'and','contrast','past'}:
            return tuple(r for part in node.args for r in collect(part))
        if isinstance(node,Form) and node.op=='not' and isinstance(node.args[0],Atom) and node.args[0].predicate in {'state','unresolved_property'}:
            # Negating a property does not erase its independently addressed
            # episode participant. Never create a kind/witness from negation.
            subject=dict(node.args[0].roles).get('subject')
            return (subject,) if isinstance(subject,Ref) and subject.sort=='entity' else ()
        if not isinstance(node,Atom):return ()
        roles=dict(node.roles)
        if node.predicate=='qualified':
            if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
                return collect(roles['content'])
            return ()
        # A meaning-valued complement is not a discourse antecedent, but
        # its matrix controller remains visible. Never descend into it.
        if node.predicate=='isa':roles={'subject':roles.get('subject')}
        elif 'content' in roles:roles={k:v for k,v in roles.items() if k in {'subject','recipient'}}
        from .relational import description_references
        return tuple(r for v in roles.values() for r in ((v,) if isinstance(v,Ref) and v.sort in {'entity','kind','agent'} else description_references(v)))
    return tuple(dict.fromkeys(collect(choice.node)))


# Attention is a bounded preference over source-owned meanings, not a proof.
# Keep the same state in graph composition and conversational reference lookup.
_ATTENTION_DECAY = .5
_ATTENTION_FLOOR = .05
_ATTENTION_CAP = 3.


def _matrix_atoms(node):
    """Only positive matrix operations; do not attend to embedded assertions."""
    if isinstance(node,Form) and node.op in {'and','contrast','past'}:
        for part in node.args:yield from _matrix_atoms(part)
    elif isinstance(node,Atom):
        roles=dict(node.roles)
        if node.predicate=='qualified':
            if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:yield from _matrix_atoms(roles['content'])
        elif not node.predicate.startswith('unresolved'):yield node


def _role_reference(value):
    """A unique native referential bearer, without asserting its restriction."""
    if isinstance(value,Ref):return value
    from .relational import description_references
    refs=tuple(dict.fromkeys(description_references(value)))
    return refs[0] if len(refs)==1 else None


def _owned_open_matrix(choice):
    """A retained source action owns its stated roles, not a guessed frame.

    Unlike an attention-predicted operation, this node preserves the actual
    unresolved surface and independently delimited participant addresses.
    """
    if choice.scope_open or choice.occurrence or not choice.selected:return ()
    node=choice.node
    if isinstance(node,Form) and node.op=='past':node=node.args[0]
    if not isinstance(node,Atom) or node.predicate!='unresolved_action':return ()
    roles=dict(node.roles)
    subject=_role_reference(roles.get('subject'))
    if (subject is None or subject.sort!='entity'
            or not isinstance(roles.get('surface'),str)):return ()
    return (node,)


def _controllers(choice):
    return {subject for n in (*_matrix_atoms(choice.node),*_owned_open_matrix(choice))
            if (subject:=_role_reference(dict(n.roles).get('subject'))) is not None}


def _direct_attention(choice):
    """Independent matrix participants and native operation coordinates.

    Dependent references do not reward their own choice. Operation activation
    is not an operation assertion, alias, or type fact.
    """
    if choice.scope_open or choice.occurrence or not (choice.lexical or _owned_open_matrix(choice)):return {}
    refs=set(mention_refs(choice))-{ref for _,ref in choice.bindings}
    weights={r:1. for r in refs}
    for node in (*_matrix_atoms(choice.node),*_owned_open_matrix(choice)):
        subject=_role_reference(dict(node.roles).get('subject'))
        # Role continuity is independent of operation meaning. Do not
        # activate a fictitious native frame for an unknown surface.
        if node.predicate=='unresolved_action':
            if subject in refs:
                weights[subject]=1.4
            continue
        weights[('frame',node.predicate)]=.5
        if subject in refs:
            weights[subject]=1.4
            weights[('controller',node.predicate,subject)]=1.
        # Preserve role-specific activation, not merely a bag of entities.
        # A dependent reference must not earn independent role evidence.
        for role,value in node.roles:
            if value in refs:weights[('role',node.predicate,role,value)]=.6
    return weights


def _attend(previous, evidence=()):
    """Decay once per source unit, then add bounded independent activation."""
    active={r:v*_ATTENTION_DECAY for r,v in previous.items() if v*_ATTENTION_DECAY>=.01}
    for r,w in dict(evidence).items():active[r]=min(_ATTENTION_CAP,active.get(r,0.)+w)
    return active


def _relative_attention(active, coordinate, domain, *, scale=2.3, cap=3.):
    from math import log
    if len(domain)<2 or coordinate not in domain:return 0.
    peak=max(active.get(r,0.) for r in domain)
    return max(-cap,scale*log((_ATTENTION_FLOOR+active.get(coordinate,0.))/(_ATTENTION_FLOOR+peak)))


def _attention_cost(world, active, choice, group, seq):
    """Source-owned relative preference; native legality is evaluated first.

    Compare references within a path, and native operation alternatives only
    where they own the same source span and controller. Keep all alternatives.
    """
    if world.chronological or not active:return 0.
    refs={r for c in seq for r in mention_refs(c)} if choice.bindings else set()
    cost=0.
    for pronoun,ref in choice.bindings:
        domain={r for c in group for p,r in c.bindings if p==pronoun and r in refs}
        cost+=_relative_attention(active,ref,domain)
        # A controller can remain the topic across an unresolved interaction.
        # This is a path-local preference, not fresh independent evidence.
        # Only compare the same dependent personal reference, never award
        # a guessed referent another mention or discard the alternatives.
        if (pronoun in {'he','she','him','her'} and seq and
                (_owned_open_matrix(seq[-1]) or _owned_open_matrix(choice))):
            preceding=_controllers(seq[-1])
            if len(preceding)==1 and preceding<=domain and ref in _controllers(choice):
                cost+=2.3 if ref in preceding else 0.
    # Do not reward inferred, ungrounded or differently scoped operations.
    # Frame and controller-specific activation jointly favor an already
    # relevant sense, but cannot introduce a sense missing from the candidates.
    if choice.lexical and not choice.occurrence and not choice.scope_open:
        roots=list(_matrix_atoms(choice.node))
        if len(roots)==1 and roots[0].predicate in world.seed['frames']:
            root=roots[0];subject=dict(root.roles).get('subject')
            frames=set()
            for c in group:
                if not c.lexical or c.occurrence or c.scope_open or c.selected!=choice.selected or c.bindings!=choice.bindings:continue
                ns=list(_matrix_atoms(c.node))
                if len(ns)!=1 or ns[0].predicate not in world.seed['frames']:continue
                n=ns[0]
                if dict(n.roles).get('subject')!=subject:continue
                if isinstance(c.node,Form)!=isinstance(choice.node,Form) or isinstance(c.node,Form) and c.node.op!=choice.node.op:continue
                if sorted(map(repr,dict(n.roles).values()))!=sorted(map(repr,dict(root.roles).values())):continue
                frames.add(n.predicate)
            cost+=_relative_attention(active,('frame',root.predicate),{('frame',f) for f in frames},scale=.3,cap=.35)
            cost+=_relative_attention(active,('controller',root.predicate,subject),{('controller',f,subject) for f in frames},scale=.4,cap=.65)
    return max(-3.,cost)


def attention_receipt(active):
    return [{'coordinate':encode(r),'activation':round(v,6)} for r,v in sorted(active.items(),key=lambda x:(-x[1],repr(x[0])))]


def _source_evidence(row):
    """Weak independent source anchors, even when no proposition survives."""
    from .model import decode
    evidence={}
    chart=row.get('source_activation',{})
    for m in chart.get('mentions',()):
        if 'delimited_nominal' in m['reasons'] or 'lexical_kind' in m['reasons'] or 'contextual_nominal' in m['reasons']:
            evidence[decode(m['reference'])]=.35
    for m in chart.get('named_references',()):evidence[decode(m['reference'])]=.35
    for f in chart.get('open_contracts',()):evidence[('frame',f['frame'])]=.2
    # Activate independently addressed role requirements even when the clause
    # has no complete root. A unique local role is weak evidence of relevance,
    # not a type fact. Never feed a guessed antecedent back into itself.
    from .meaning_search import addressed_roles
    identity=chart.get('situated_identity',{})
    mentions=(*identity.get('introduced',()),*identity.get('resumed',()))
    addresses={tuple(m['span']):decode(m['reference']) for m in mentions}
    for role,c,expected,terms in addressed_roles(chart):
        if any(t['scope_tokens'] for t in terms):continue
        ref=addresses.get(tuple(c['span']),decode(c['reference']))
        frames={t['frame'] for t in terms}
        evidence[('requires',ref,expected)]=.15
        if len(frames)!=1:continue
        frame=next(iter(frames));evidence[('role',frame,role,ref)]=.15
        if role=='subject':evidence[('controller',frame,ref)]=.15
    for m in mentions:
        # Every independent mention contributes to its own native identity;
        # the first mention must not consume the category's whole attention.
        kind=decode(m['kind']);ref=decode(m['reference'])
        evidence[ref]=max(evidence.get(ref,0.),evidence.get(kind,.35))
    # Keep the kind coordinate only if an independent, unbound mention
    # still requires it. It is not a substitute for an instance coordinate.
    for m in mentions:
        kind=decode(m['kind'])
        if all(tuple(x['span']) in addresses for x in chart.get('mentions',()) if decode(x['reference'])==kind):evidence.pop(kind,None)
    return evidence


def _merge_attention(weak, direct):
    # Multiple representations of the same source evidence are not repeated
    # independent observations. Take the stronger weight, never their sum.
    return {**weak,**{r:max(weak.get(r,0.),v) for r,v in direct.items()}}


def _source_attention(groups,source_rows):
    """Pre-clause attention: lexical mentions plus common independent matrix roles.

    Source mentions are weak evidence; only roles common to all alternatives
    receive the higher matrix activation. This does not manufacture a path.
    """
    from .model import decode
    by_unit={row['index']:row for row in source_rows};active={};start=0
    # The prior source receipt is the prefix state BEFORE that unit. Reuse
    # it only in the normal contiguous reader prefix, otherwise replay.
    if groups and len(source_rows)==len(groups) and source_rows[-1]['index']==len(groups)-1:
        prior=source_rows[-1].get('source_activation',{}).get('prior_attention')
        if prior is not None:
            active={decode(r['coordinate']):r['activation'] for r in prior};start=len(groups)-1
    for i in range(start,len(groups)):
        group=groups[i]
        evidence=_source_evidence(by_unit.get(i,{}))
        if group:
            direct=[_direct_attention(c) for c in group]
            for r in set.intersection(*(set(d) for d in direct)):
                evidence[r]=max(evidence.get(r,0.),min(d[r] for d in direct))
        active=_attend(active,evidence)
    return active


def reference_hints(world,groups,source_rows=()):
    # Candidate universe from earlier source groups, not from guessed new
    # world entities. Do not cap silently: proposal budget handles overflow.
    refs=tuple(dict.fromkeys(r for group in groups for c in group for r in mention_refs(c)))
    # A repeatedly encountered native nominal can disambiguate a later
    # surface form without supplying a type fact or a new lexical entry.
    nominal={}
    for i,group in enumerate(groups):
        if group and all(c.lexical and not c.scope_open and not c.occurrence for c in group):
            for ref in set.intersection(*(set(mention_refs(c)) for c in group)):
                if ref.sort=='kind':nominal.setdefault(ref,[]).append(i)
    # Surface familiarity is independent of a successfully composed root.
    # Only source-delimited operands are reused, not arbitrary lexical matches
    # or inferred existence. The original source address is retained.
    from .model import decode
    activation_sources={};group_sources={};category_sources={}
    for row in source_rows:
        from .meaning_search import addressed_roles
        chart=row.get('source_activation',{})
        role_nominals={(decode(c['reference']),tuple(c['span'])) for _,c,_,_ in addressed_roles(chart) if 'native_role_nominal' in c['basis']}
        for m in chart.get('mentions',()):
            if 'delimited_nominal' not in m['reasons'] and (decode(m['reference']),tuple(m['span'])) not in role_nominals:continue
            ref=decode(m['reference']);i=row['index']
            if i not in nominal.setdefault(ref,[]):nominal[ref].append(i)
            receipt={'unit':i,'span':m['span']}
            activation_sources.setdefault(ref,[]).append(receipt)
            if m.get('count_hypothesis',0)>1:
                collective=chart.get('situated_identity',{}).get('collective')
                if collective and tuple(collective['span'])==tuple(m['span']):
                    group_ref=decode(collective['reference'])
                    group_sources.setdefault(group_ref,[]).append({**receipt,'count_hypothesis':m['count_hypothesis'],'member_kind':collective['kind']})
                else:group_sources.setdefault(ref,[]).append({**receipt,'count_hypothesis':m['count_hypothesis']})
    # Exact category relations provide *candidate* demonstrative antecedents.
    # Only common positive roots are considered; preserve their source address.
    from .concept_frontier import positive
    for i,group in enumerate(groups):
        if not group or any(c.scope_open or c.occurrence or not c.lexical for c in group):continue
        common=set.intersection(*(set(positive(c.node)) for c in group))
        for n in common:
            if not isinstance(n,Atom) or n.predicate!='isa':continue
            r=dict(n.roles);sub,kind=r.get('subject'),r.get('kind')
            if not all(isinstance(v,Ref) and v.sort=='kind' for v in (sub,kind)):continue
            entry=category_sources.setdefault(kind,{})
            entry.setdefault(sub,[]).append({'unit':i,'span':list(group[0].selected),'category':encode(kind)})
    associations=[]
    generic_controllers={}
    def generic_subjects(node):
        if isinstance(node,Form) and node.op in {'and','contrast','past','generic'}:
            for child in node.args:yield from generic_subjects(child)
        elif isinstance(node,Atom):
            content=_qualified_source_content(node)
            if content is not None:yield from generic_subjects(content)
            elif node.predicate in {'unresolved_action','unresolved_property','state','isa',*world.seed['frames']}:
                ref=dict(node.roles).get('subject')
                if isinstance(ref,Ref) and ref.sort=='kind':yield ref
    for i,group in enumerate(groups):
        for choice in group:
            if choice.occurrence or choice.scope_open:continue
            # Bare plural category controllers stay category references. A
            # continuation does not create an individual or a counted group.
            # Require the exact source nominal at the matrix boundary; plural
            # morphology supplies a candidate, never a singular alias/type.
            from .language import Grounder
            grounder=Grounder(world);ts=grounder.tokens(choice.source);low=[str(t).casefold() for t in ts]
            for ref in generic_subjects(choice.node):
                label=ref.name.split();surface=low[:len(label)]
                normalized=[*surface[:-1],grounder.nominal_head(surface[-1])] if surface else []
                if (label and normalized==label and surface[-1].endswith('s')
                        and not surface[-1].endswith(('ss','us','is'))):
                    generic_controllers.setdefault(ref,[]).append(i)
            if not choice.lexical:continue
            for owner,member,root in _reference_associations(choice.node):
                if owner.sort=='entity' and member.sort=='entity':
                    row=(i,owner,member,semantic_key(root))
                    if row not in associations:associations.append(row)
    return {'@attention':_source_attention(groups,source_rows), '@category_sources':{k:tuple(v.items()) for k,v in category_sources.items()},'@nominal':tuple(sorted(nominal,key=repr)), '@nominal_sources':nominal, '@activation_sources':activation_sources, '@group_sources':group_sources,'@associations':tuple(associations),'@generic_sources':generic_controllers,
            'they':tuple(generic_controllers),'them':tuple(generic_controllers),
            'it':tuple(r for r in refs if world.compatibility(r,'person') is not True),
            'he':tuple(r for r in refs if not (r.sort=='entity' and r in group_sources) and world.compatibility(r,'living thing') is not False),
            'she':tuple(r for r in refs if not (r.sort=='entity' and r in group_sources) and world.compatibility(r,'living thing') is not False),
            'him':tuple(r for r in refs if not (r.sort=='entity' and r in group_sources) and world.compatibility(r,'living thing') is not False),
            'her':tuple(r for r in refs if not (r.sort=='entity' and r in group_sources) and world.compatibility(r,'living thing') is not False)}


def path_signature(choices):
    return tuple((semantic_key(c.node),c.occurrence,c.bindings) for c in choices)


def _reference_associations(node,past=False):
    """Explicit positive ownership can identify a historical participant.

    Looking up that participant does not reassert possession now. Keep the
    original tense in the dependency key, and never inspect reported,
    negative, conditional or modal content for an actual association.
    """
    if isinstance(node,Form) and node.op in {'and','contrast'}:
        for child in node.args:yield from _reference_associations(child,past)
    elif isinstance(node,Form) and node.op=='past':
        for child in node.args:yield from _reference_associations(child,True)
    elif isinstance(node,Atom):
        content=_qualified_source_content(node)
        if content is not None:yield from _reference_associations(content,past)
        elif node.predicate=='has':
            roles=dict(node.roles);owner=roles.get('subject');member=roles.get('object')
            if isinstance(owner,Ref) and isinstance(member,Ref):
                yield owner,member,Form('past',(node,)) if past else node


def _reference_valid(world,seq,choice,typing,base_graph):
    if choice.context_paths and path_signature(seq) not in choice.context_paths:return False
    if choice.reference_dependencies:
        available={(owner,member,semantic_key(root)) for prior in seq
                   if prior.lexical and not prior.occurrence and not prior.scope_open
                   for owner,member,root in _reference_associations(prior.node)}
        if any((owner,member,key) not in available for _,owner,member,key in choice.reference_dependencies):return False
    if not choice.bindings:return True
    # Antecedent must actually occur in this path, not merely a competing path.
    refs={r for c in seq for r in mention_refs(c)}
    from .relational import kind_evidence
    graph={**base_graph}
    for sub,parent in typing:graph[sub]=[*graph.get(sub,()),(parent,'hypothetical:type')]
    for pronoun,ref in choice.bindings:
        if ref not in refs:return False
        if pronoun in {'he','she','him','her'} and getattr(world,'situated_reading',False) and ref in world.entities and world.entities[ref].label.startswith('@collective:'):return False
        if pronoun in {'they','them'}:
            if ref.sort!='kind':return False
            continue
        expected='person' if pronoun=='it' else 'living thing'
        fit,_=kind_evidence(world,ref,expected,world.step,graph=graph)
        if pronoun=='it' and fit is True or pronoun!='it' and fit is False:return False
    return True


def _read(world,delta,ref,slot):
    if (ref,slot) in delta:
        value=delta[ref,slot]
        return [] if value is None else [(value,'hypothetical:delta')]
    if (ref,'*') in delta:return []
    return world.values(ref,slot,world.step)


def _positive_types(node):
    # Project only direct positive classification; no leakage across scope.
    if isinstance(node,Atom) and node.predicate=='qualified':
        roles=dict(node.roles)
        if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:return _positive_types(roles['content'])
    if isinstance(node,Form) and node.op=='and':
        return tuple(edge for c in node.args for edge in _positive_types(c))
    if isinstance(node,Atom) and node.predicate=='isa':
        r=dict(node.roles);a,b=r.get('subject'),r.get('kind')
        if isinstance(a,Ref) and isinstance(b,Ref) and b.sort=='kind':return ((a,b),)
    return ()


def interaction_evidence(world,node,*,limit=64):
    """Applicable learned interactions are preferences, never exclusive types.

    A conditional about machines does not establish that only machines can
    perform the operation. Keep incompatible/unmodeled referents available;
    record exactly which independently acquired model supports a hypothesis.
    """
    from .concepts import action_rules,related_action_forms
    from .relational import kind_evidence
    if not isinstance(node,Atom) or node.predicate!='unresolved_action':return []
    roles=dict(node.roles);surface=roles.pop('surface',None)
    if not isinstance(surface,str):return []
    evidence=[]
    for i,model in enumerate(action_rules(world)):
        if i>=limit:break
        trace=world.traces[model['id']]
        if 'source_only_learning' not in trace.interpretation:continue
        if not related_action_forms(surface,model['surface'],extended=True) or set(roles)!=set(model['roles']):continue
        checks=[]
        for role,expected in model['roles'].items():
            state,proof=kind_evidence(world,roles[role],expected.name,world.step)
            assumed=False
            if state is None:
                from .operation_frontier import candidate_category
                category=candidate_category(world,roles[role])
                if category is not None and roles[role].sort=='entity':
                    state,proof=kind_evidence(world,category,expected.name,world.step);assumed=True
            checks.append({'role':role,'reference':encode(roles[role]),'requires':encode(expected),'status':state,'proof':list(proof),'assumed_category':assumed})
        evidence.append({'trace':model['id'],'input':trace.input_id,'text':trace.text,
            'roles':checks,'applicable':all(r['status'] is True for r in checks),
            'asserted':False,'exclusive_domain':False})
    # Ordinary-reading models are a weaker source of relevance than a
    # reviewed explicit rule. They are never proof traces or exclusive types.
    if getattr(world,'_reading_observations',()):
        from .reading_induction import match_model
        for model in world._reading_observations[:limit]:
            match=match_model(world,surface,roles,model)
            if match is not None:evidence.append({**match,'observational':True,'asserted':False,'exclusive_domain':False})
    return evidence


def _advance(world,delta,choice,typing,base_graph,static):
    """Pure native transition prediction, not proof or authenticated history."""
    n=choice.node;spec=world.seed['frames'].get(n.predicate) if isinstance(n,Atom) else None
    roles=dict(n.roles) if isinstance(n,Atom) else {};read=lambda r,d:_read(world,delta,r,d)
    # Native role constraints are static here. Containment checks for actual
    # writes run against the sparse overlay, not the stale initial state.
    key=n,choice.occurrence
    if key not in static:
        static[key]=(constraints(world,n),{r:world.compatibility(roles[r],k) for r,k in spec['roles'].items() if k!='entity'} if spec else {},instance_frame(world,roles,spec) if spec else False)
    valid,types,instance=static[key]
    if not valid:raise Gap('graph_native_constraints')
    fit=0.;causal=False;writes=[];footprint=()
    if spec:
        if typing:
            from .relational import kind_evidence
            graph={**base_graph}
            for sub,parent in typing:graph[sub]=[*graph.get(sub,()),(parent,'hypothetical:type')]
            types=dict(types)
            for r,k in spec['roles'].items():
                if r not in types:continue
                compatible,_=kind_evidence(world,roles[r],k,world.step,graph=graph)
                if compatible is False:raise Gap('graph_context_type_conflict')
                if compatible is True:types[r]=True
        fit+=sum(.8 if value is True else -.7 for value in types.values())
        if choice.occurrence:
            if not instance:raise Gap('graph_instance_required')
            guards=guard_checks(spec,roles,read)
            if any(x['status']=='violated' for x in guards):raise Gap('graph_guard_violation')
            fit+=sum(.7 if x['status']=='satisfied' else -.7 for x in guards)
            causal=any(x['status']=='satisfied' and 'hypothetical:delta' in x['evidence'] for x in guards)
        if instance and (spec.get('stative') or choice.occurrence and world.chronological):
            try:writes=effects(world.seed,spec,roles,read)
            except Gap as exc:
                if not str(exc).startswith(('unresolved_effect_input:','effect_constraint:')):raise
                fit-=1.
            if choice.occurrence and world.chronological:footprint=possible_changes(spec,roles)
    else:
        rows=state_rows(n)
        if rows is not None and all(actual_instance(world,r) for r,_,_ in rows):writes=[(r,d,v,()) for r,d,v in rows]
        if isinstance(n,Atom) and n.predicate=='isa' and world.compatibility(roles['subject'],roles['kind'].name) is False:fit-=4.
        if isinstance(n,Atom) and n.predicate=='unresolved_action':
            key=('interaction',n)
            if key not in static:static[key]=interaction_evidence(world,n)
            # One independently grounded interaction can outweigh recency;
            # repeating equivalent models does not multiply the reward.
            if any(e['applicable'] and not e.get('observational') and not any(r.get('assumed_category') for r in e['roles']) for e in static[key]):fit+=2.5
            elif any(e['applicable'] and not e.get('observational') for e in static[key]):fit+=1.5
            elif any(e['applicable'] and e.get('observational') for e in static[key]):fit+=1.
    writes=validated_writes(world.seed,writes,lambda r:actual_instance(world,r),read)
    nxt=dict(delta)
    for r,d in footprint:
        if d=='*':
            for key in tuple(nxt):
                if key[0]==r:nxt.pop(key)
        nxt[r,d]=None
    for r,d,v,_ in writes:nxt[r,d]=v
    fit+=min(2,len(writes))*.4
    return nxt,fit,causal,tuple((r,d,v) for r,d,v,_ in writes),footprint


def solve(world,groups,*,observed_after=(),limit=512,_frontier=None,source_rows=()):
    """Search ordered alternatives. Bounds are hard: exhaustion => no winner.

    Missing groups remain open. Unknown senses need independent final-state
    evidence or a later known guard satisfied by their own predicted write.
    The latter ranks a hypothesis only; it does not establish causation.
    """
    if not 1<=limit<=4096:raise Gap('graph_budget')
    groups=tuple(tuple(g) for g in groups)
    if len(groups)>32:raise Gap('graph_group_budget')
    if source_rows and len(source_rows)!=len(groups):raise Gap('graph_attention_source_alignment')
    weak=tuple(_source_evidence(row) for row in source_rows) if source_rows and not world.chronological else tuple({} for _ in groups)
    observations=[]
    for obs in observed_after:
        rows=state_rows(world.normalize(obs))
        if rows is None or any(not actual_instance(world,r) for r,_,_ in rows):raise Gap('graph_observation')
        observations.extend(rows)
    if len(observations)>16 or len({(r,d) for r,d,_ in observations})!=len(observations):raise Gap('graph_observation_budget')
    attempted=0;rejected={};paths=[((),{},0.,{},frozenset(),(),{},0.)];exhausted=False
    base_graph=world.kind_edges();static={}
    start=0
    if _frontier is not None and _frontier.get("world") is world and _frontier.get("limit")==limit and groups[:len(_frontier["groups"])]==_frontier["groups"] and weak[:len(_frontier["groups"])]==_frontier.get("weak"):
        start=len(_frontier["groups"]);paths=_frontier["paths"];attempted=_frontier["attempted"];rejected=dict(_frontier["rejected"]);exhausted=_frontier["exhausted"];static=_frontier["static"];base_graph=_frontier["base_graph"]
    prior_attempted=attempted
    # Track unknown-write ownership per address by replay-free delta diff.
    # A known later guard supplies evidence only if it reads that write.
    for group,source_evidence in zip(groups[start:],weak[start:]):
        if exhausted:break
        if not group:
            paths=[(seq,delta,score,owners,explained,typing,_attend(active,source_evidence),attention_score)
                   for seq,delta,score,owners,explained,typing,active,attention_score in paths]
            continue
        next_paths=[]
        for seq,delta,score,owners,explained,typing,active,attention_score in paths:
            feasible=[]
            for c in group:
                if attempted>=limit:exhausted=True;break
                attempted+=1
                try:
                    if not _reference_valid(world,seq,c,typing,base_graph):raise Gap("graph_antecedent_path_conflict")
                    d,fit,causal,writes,footprint=_advance(world,delta,c,typing,base_graph,static)
                except (Gap,ValueError,TypeError,KeyError,WorkLimit) as exc:
                    k=str(exc);rejected[k]=rejected.get(k,0)+1;continue
                feasible.append((c,d,fit,causal,writes,footprint))
            if exhausted:break
            domain=tuple(row[0] for row in feasible)
            for c,d,fit,causal,writes,footprint in feasible:
                # Only later lexical guards on unknown-written addresses
                # can add explanatory support; unrelated effects do not.
                u=dict(owners);e=set(explained)
                if c.lexical and causal and isinstance(c.node,Atom):
                    sp=world.seed['frames'].get(c.node.predicate,{})
                    roles=dict(c.node.roles)
                    e.update(u[roles[r],s] for r,s,v in sp.get('guards',()) if (roles[r],s) in u and delta.get((roles[r],s))==v)
                for r,s in footprint:
                    for address in tuple(u):
                        if address[0]==r and (s=='*' or address[1]==s):u.pop(address)
                for r,s,v in writes:
                    u.pop((r,s),None)
                    if not c.lexical and {x for x,_ in _read(world,delta,r,s)}!={v}:u[r,s]=len(seq)
                preference=_attention_cost(world,active,c,domain,seq)
                updated=_attend(active,_merge_attention(source_evidence,_direct_attention(c)))
                next_paths.append((seq+(c,),d,score+c.score+fit,u,frozenset(e),tuple(dict.fromkeys((*typing,*_positive_types(c.node)))),updated,attention_score+preference))
            if exhausted:break
        if exhausted:break
        paths=next_paths
        if not paths:break
    if _frontier is not None:
        _frontier.update(world=world,limit=limit,groups=groups,weak=weak,paths=paths,attempted=attempted,rejected=dict(rejected),exhausted=exhausted,static=static,base_graph=base_graph)
    ranked={};pending={}
    if not exhausted:
        for seq,delta,score,owners,explained,typing,active,attention_score in paths:
            if not seq:continue
            agreements=set();contradictions=0
            for r,d,v in observations:
                before={x for x,_ in world.values(r,d,world.step)};after={x for x,_ in _read(world,delta,r,d)}
                if after=={v} and before!={v}:agreements.add((r,d));score+=5.
                elif after and v not in after:contradictions+=1;score-=5.
            # Unknown-sense inference requires its changed address to be
            # constrained, not merely a different independently observed event.
            required={i for i,c in enumerate(seq) if not c.lexical}
            missing=required-({owners[a] for a in agreements if a in owners}|set(explained))
            # Equal propositions can still carry different reference owners
            # (for example two possible possessors of the same member). Keep
            # those dependencies for later mentions instead of retaining only
            # the highest-scored owner's identical surface proposition.
            key=tuple((semantic_key(c.node),c.occurrence,c.bindings,c.reference_dependencies) for c in seq)
            old=(pending if missing else ranked).get(key)
            row={'choices':seq,'delta':delta,'score':round(score+attention_score,6),'native_score':round(score,6),'attention_score':round(attention_score,6),'attention':attention_receipt(active), 'observed_agreement':len(agreements),'observed_contradictions':contradictions,'causal_explanations':len(explained)}
            if missing:row['unresolved_sense_indices']=tuple(sorted(missing))
            if old is None or row['score']>old['score']:(pending if missing else ranked)[key]=row
    rows=sorted(ranked.values(),key=lambda r:(-r['score'],repr(r['choices'])))
    margin=rows[0]['score']-rows[1]['score'] if len(rows)>1 else None
    winner=rows[0] if rows and (margin is None or margin>=.75) else None
    from .situations import common_projections
    roots=[]
    for row in rows:
        nodes=tuple(c.node for c in row['choices'] if not c.occurrence)
        if nodes:roots.append(nodes[0] if len(nodes)==1 else Form('and',nodes))
    shared=common_projections(roots) if len(roots)==len(rows) and len(roots)>1 else []
    return {'source_indices':tuple(i for i,g in enumerate(groups) if g),'pending_hypotheses':sorted(pending.values(),key=lambda r:(-r['score'],repr(r['choices']))), 'shared_hypotheses':[encode(n) for n in shared],'status':'exhausted' if exhausted else 'preferred_hypothesis' if winner else 'ambiguous' if rows else 'unresolved','winner':winner,'ranked':rows,'attempted':attempted,'new_attempted':attempted-prior_attempted,'reused_groups':start,'rejected':rejected,'exhausted':exhausted,'margin':margin,'support_verified':False}


def narrative_prefix(world,tokens):
    """An explicit matrix-initial sequence boundary, not a new event.

    Return source-token indices, so both island providers preserve ownership.
    Epistemic and causal markers are not transparent sequence boundaries.
    """
    if not getattr(world,'situated_reading',False) or len(tokens)<2:return ()
    if str(tokens[0]).casefold() not in {'then','afterward','afterwards','subsequently'}:return ()
    return (0,1) if len(tokens)>2 and tokens[1]==',' else (0,)


def _scope(world,text,p,tokens):
    """Conservative source ownership review, not a universal scope parser.

    Unknown governing material in the same island is a barrier. Unattached
    trailing modifiers are not discarded merely because a score is high.
    """
    low=[str(t).lower() for t in tokens];ids=set(p.indices);depth=0;active=[]
    for i,w in enumerate(low):
        if w in {'(','[','{'}:depth+=1
        elif w in {')',']','}'}:depth-=1
        elif not depth:active.append(i)
    if not active:return False
    first=min(ids);last=max(ids)
    # Material preceding the selected participant in the same island must
    # be a recognized transparent discourse adverb or be accounted for.
    left=[i for i in active if i<first];last_cut=max((i for i in left if low[i] in PUNCT),default=-1)
    # A comma ends an adjunct's words, not its governing scope. Only the
    # recursive native constructor can establish how a leading condition or
    # comparison relates to the later matrix; lexical search cannot discard
    # that prefix and certify the matrix by itself.
    if last_cut>=0 and low[0] in {'as','when','while','if','unless','although','though','because','before','after'}:
        return False
    unknown_left=[low[i] for i in left if i>last_cut and low[i] not in world.seed.get('discourse_adverbs',{})]
    if unknown_left:return False
    tail=[low[i] for i in active if i>last]
    if tail and tail[0] in PUNCT:tail=tail[1:]
    if not tail:return True
    # Explicit scope tokens can govern a previous proposition; do not
    # strip a trailing modal, alternative or conditional. A relative or
    # nominal/purpose attachment is retained as an unresolved dependency.
    if tail[0] in SCOPE|{'or','and'}|set(world.seed['modal_forms']):return False
    if tail[0] in {'of','for','that','which','who'}:return True
    # A purpose infinitive or nominal restriction retains its scope and
    # cannot erase the independently owned positive matrix. A modal,
    # negation or alternative anywhere in the deferred tail stays open.
    if not world.chronological and tail[0] in {'to','with'} and not set(tail)&(SCOPE|set(world.seed['modal_forms'])|{'or','but','rather','instead','according'}):return True
    # Morphological event attachment is a hypothesis; retain it only when
    # there is an explicit following relation boundary, not a bare modifier.
    if len(tail)>1 and tail[0].endswith(('ed','ing')) and tail[1] in MARKERS:return True
    # Other prepositional adjuncts can express epistemic qualification
    # (rather than entity restriction). Leave scope open and abstain.
    return False


def propose_unit(world,text,*,limit=128,surface_hints=None,references=None,ordered_lexical=False,category_wrappers=False,reference_scope=False,activation=None):
    raw=search(world,text,limit=limit,_proposals=True,_graph=True,_surface_hints=surface_hints,_reference_hints=references,_ordered_lexical=ordered_lexical,_category_wrappers=category_wrappers,_reference_scope=reference_scope)
    if raw['exhausted']:return (),True,{'generation':'exhausted'}
    tokens=raw.get('tokens',());choices={};rejected=0;contextual_nominals=[];open_choices=[]
    from dataclasses import replace
    from .model import decode
    active={decode(r['coordinate']):r['activation'] for r in (activation or {}).get('prior_attention',())}
    prefix=narrative_prefix(world,tokens) if references else ()
    for p in raw.get('proposals',()):
        if prefix and p.indices and min(p.indices)==len(prefix):
            p=replace(p,indices=tuple(sorted((*prefix,*p.indices))))
        admitted=_scope(world,text,p,tokens)
        if not admitted:
            rejected+=1
            # A source-owned native root may still participate in attention
            # when the outer attachment is undecoded. This is not an assertion
            # and cannot enter the proof intersection. Require a contiguous
            # matrix prefix, independently active native roles and an exact
            # lexical contract; don't rescue an arbitrary embedded clause.
            ids=tuple(p.indices);roots=list(_matrix_atoms(p.node))
            if (not active or not p.lexical_support or p.occurrence or p.bindings or not ids
                    or ids!=tuple(range(max(ids)+1)) or len(roots)!=1
                    or not constraints(world,p.node)):
                continue
            root=roots[0];roles=dict(root.roles);subject=roles.get('subject')
            tail=[str(t).casefold() for t in tokens[max(ids)+1:]]
            if not tail or not active.get(subject) or not active.get(('controller',root.predicate,subject)):
                continue
            # The remaining material is a potential attachment, never an
            # opportunity to discard governing scope or to invent a role.
            if tail[0] not in MARKERS or set(tail)&(SCOPE|JOIN|set(world.seed['modal_forms'])|{'but','rather','instead','according','dream','story','fiction','suppose','imagine','perhaps','maybe','probably','\"','“','”',"'",';',':' }):
                continue
            p=replace(p,scope_open=True)
        selected=tuple((tokens[j].start,tokens[j].end) for j in p.indices);ids=set(p.indices);spans=[];start=None
        for j in range(len(tokens)+1):
            if j<len(tokens) and j not in ids:
                if start is None:start=j
            elif start is not None:spans.append((tokens[start].start,tokens[j-1].end));start=None
        # Context-supported nominal sense is still provisional. The
        # exact operand span remains a dependency, even if consumed.
        if p.context_indices:
            context_span=(tokens[p.context_indices[0]].start,tokens[p.context_indices[-1]].end)
            spans.append(context_span)
            ref=next(dict(n.roles)['object'] for n in atoms(p.node) if n.predicate=='has')
            receipt={'referent':encode(ref),'span':context_span,'source_units':(references or {}).get('@nominal_sources',{}).get(ref,[]),'status':'nominal_sense_hypothesis','activation_sources':(references or {}).get('@activation_sources',{}).get(ref,[])}
            if receipt not in contextual_nominals:contextual_nominals.append(receipt)
        c=Choice(p.node,p.occurrence,(3. if p.lexical_support else -3.)+surface_evidence(tokens,ids,p.anchor)+p.prior-(4. if p.scope_open else 0.),p.lexical_support,text,selected,tuple(spans),p.scope_open,p.sense,p.bindings)
        key=semantic_key(p.node),p.occurrence,p.bindings
        if not admitted:
            open_choices.append(replace(c,sense='attention_owned_open_scope'))
            continue
        if key not in choices or c.score>choices[key].score:choices[key]=c
    # A native constraint bound by the pre-clause activation pass remains
    # available when no complete proposition could be generated. It is a
    # partial source-owned description, never a new lexical rule.
    if not choices and activation:
        from .model import decode
        for a in activation.get('nominal_constraints',()):
            node=decode(a['meaning']);owner=decode(a['owner'])
            c=Choice(node,False,3.,True,text,tuple(a['selected']),tuple(a['deferred']),False,'activated_nominal_constraint',anchors=(owner,))
            choices[semantic_key(node),False,()]=c
    # Keep the source-owned alternatives in the same generation frontier.
    # Complete independent providers may supersede them; never let an open
    # reading displace a fully owned candidate just by having a higher score.
    if activation is not None:
        frontier=activation.get('role_frontier',{})
        # Scope-preserving preactivation is an input to this existing open
        # frontier. Incomplete role terms remain inspectable, not graph roots.
        terms=frontier.get('terms',())
        if not frontier.get('exhausted') and terms and all('scoped_meaning' in t and not t['open_roles'] for t in terms):
            for t in terms:
                node=decode(t['scoped_meaning'])
                if constraints(world,node):
                    open_choices.append(Choice(node,False,1.+min(2.,t['activation']),True,text,tuple(t['selected']),tuple(t['deferred']),True,'attention_owned_open_scope'))
        activation['open_scope_candidates']=[{'meaning':encode(c.node),'selected':c.selected,'deferred':c.deferred,'score':c.score,'asserted':False} for c in dict.fromkeys(open_choices)]
    return tuple(choices.values()),False,{'proposed':len(raw.get('proposals',())),'scope_withheld':rejected,'generation_rejections':raw['rejected'],**({'contextual_nominals':contextual_nominals} if contextual_nominals else {})}



def _open_source_role(node,subject,text,anchor):
    """A source-owned incomplete frame remains opaque to fact projection."""
    a,b=anchor
    return atom('unresolved_fragment',subject=subject,content=node,surface=text[a:b],
                start=Number(a),end=Number(b),reason='source_role_unbound')


def compose_activated(world,text,activation,*,limit=64):
    """Jointly bind source-activated native contracts around an owned controller.

    This is a bounded positive-matrix experiment. Open arguments stay open;
    no type fact, lexical alias, event or source assertion is created. A
    contextual-only operand is a conditional hypothesis, not a proof premise.
    """
    from itertools import product
    from .model import decode,Var
    from .language import Grounder,ARTICLE,BE,HAVE,AUX,PRONOUN,explicit_past_surface,check_lexical_domains,lexical_frame,bare_destination
    from .grounding import role_assignments
    from .meaning_search import TEMPORAL_ADJUNCTS
    info={'status':'not_applicable','checks':0,'alternatives':[],'exhausted':False}
    if world.chronological or not activation or not activation.get('open_contracts'):return (),info
    if activation.get('exhausted'):info.update(status='activation_domain_open',exhausted=True);return (),info
    g=Grounder(world);ts=g.tokens(text);low=[str(t).casefold() for t in ts]
    reports={f for sp in world.seed.get('clause_frames',{}).values() for f in sp['forms']}
    blocked=SCOPE|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|reports|set(world.seed.get('intent_forms',()))|{'or','but','as','like','which','who','that','according','probably','allegedly','supposedly','fiction','story','dream','imagine','suppose','seem','seems','appears','appear','"',"'",'“','”','‘','’',':',';','(',')','[',']','?','!'}
    if not ts or len(ts)>96 or set(low)&blocked or text.rstrip().endswith(('?','!')):return (),info
    # All lexical alternatives at a source anchor remain alternatives. No
    # distant compatible noun can displace the exact controller span.
    by_span={}
    for f in activation['open_contracts']:by_span.setdefault(tuple(f['span']),[]).append(f)
    first=min(by_span);at=next((i for i,t in enumerate(ts) if (t.start,t.end)==first),None)
    if at is None or at==0:return (),info
    start=1 if low[0] in ARTICLE else 0
    if start>=at:return (),info
    subject_span=(ts[start].start,ts[at-1].end)
    if any(w in BE|HAVE|AUX|PUNCT|JOIN for w in low[:at]):return (),info
    # Only a contiguous positive controller or a counted source pronoun
    # can seed this joint island; other discourse alternatives stay open.
    subjects={}
    for f in by_span[first]:
        for c in f['roles'].get('subject',{}).get('candidates',()):
            if tuple(c['span'])!=subject_span:continue
            if low[start] in PRONOUN:
                if at!=1 or low[start] not in {'they','them'} or not c.get('reference_sources') or not all(x.get('count_hypothesis',0)>1 for x in c['reference_sources']):continue
            elif low[start] in MARKERS:continue
            subjects[decode(c['reference'])]=c
    if not subjects:return (),info
    # A shared controller can extend over a comma/and predicate series,
    # but not across another explicitly introduced subject or finite clause.
    anchors=[first];indices={first:at};adjuncts={}
    for span in sorted(by_span)[1:]:
        j=next(i for i,t in enumerate(ts) if (t.start,t.end)==span)
        boundary=j
        while boundary>0 and low[boundary-1] in TEMPORAL_ADJUNCTS:boundary-=1
        if boundary==0 or low[boundary-1] not in {',','and'}:return (),info
        if boundary<j:adjuncts[span]=(ts[boundary].start,ts[j-1].end)
        anchors.append(span);indices[span]=j
    coordinated=len(anchors)>1
    if any(w in BE|HAVE|AUX for w in low[at+1:]):return (),info
    if not coordinated and 'and' in low[at+1:]:return (),info
    # Never guess a prepositional role from mere proximity. An overt marker
    # can address a declared native role even after a different adjunct.
    # A PP prefix must start at a marker; the rest remains an open attachment.
    def domain(f,role,subject):
        j=indices[tuple(f['span'])];sp=world.seed['frames'][f['frame']];rows=[]
        if role=='subject':return [subjects[subject]] if world.compatibility(subject,sp['roles'][role]) is not False else []
        if role not in f['roles']:return []
        markers={m for i,p in enumerate(sp.get('pattern',())[:-1]) if isinstance(p,list) and sp['pattern'][i+1]==role for m in p}
        markers.update(k for k,v in sp.get('marked_roles',{}).items() if v==role)
        markers.update(sp.get('adjuncts',{}).get(role,{}).get('markers',()))
        for c in f['roles'][role]['candidates']:
            a,b=c['span'];k=next((i for i,t in enumerate(ts) if t.start==a),None);end=next((i+1 for i,t in enumerate(ts) if t.end==b),None)
            if k is None or end is None or k<=j:continue
            lead=k-1 if k and low[k-1] in ARTICLE else k
            if markers:
                if not c.get('marker'):
                    try:bare=bare_destination(world,sp,ts[k:end])
                    except Gap:continue
                    if lead!=j+1 or bare!=decode(c['reference']):continue
                    rows.append(c);continue
                if lead<=j or low[lead-1]!=c['marker']:continue
                marker=lead-1
                # Avoid stealing a role from another finite anchor except a
                # candidate shared tail in a coordinated predicate series.
                if not coordinated and marker>j+1 and low[j+1] not in MARKERS:continue
                if coordinated and marker<=indices[anchors[-1]]:continue
                if not coordinated and marker>j+1 and any(w in world.forms for w in low[j+1:marker]):continue
            else:
                if lead!=j+1:continue
            # Keep whole nominal ownership: a shorter overlapping span may
            # not turn an unknown modifier into a separate participant.
            if end<len(ts) and low[end] not in MARKERS|PUNCT|JOIN|set(world.seed.get('topology_surfaces',{})):continue
            if set(low[k:end])&PRONOUN and 'contextual_reference' not in c['basis']:continue
            rows.append(c)
        return sorted(rows,key=lambda c:(-c.get('role_activation',c.get('prior_activation',0.)),repr(c['reference'])))
    alternatives=[]
    for subject,controller in sorted(subjects.items(),key=lambda item:(-item[1].get('role_activation',item[1].get('prior_activation',0.)),repr(item[0]))):
        lanes=[]
        for span in anchors:
            options=[]
            for f in sorted(by_span[span],key=lambda f:(-f.get('prior_activation',0.),f['frame'])):
                spec=world.seed['frames'][f['frame']];roles=list(f['roles'])
                if 'subject' not in roles or len(roles)>4:continue
                domains=[domain(f,r,subject) for r in roles]
                if not domains[roles.index('subject')]:continue
                if any(not d for d in domains):
                    missing=[r for r,d in zip(roles,domains) if not d]
                    if not (coordinated and getattr(world,'situated_reading',False)):
                        options.append({'frame':f['frame'],'span':span,'roles':{r:d for r,d in zip(roles,domains)},'open_roles':missing});continue
                    # Do not lose already bound native roles when a sibling
                    # lane succeeds. Enumerate the remaining owned domain.
                    for operands in product(*(d or [None] for d in domains)):
                        info['checks']+=1
                        if info['checks']>limit:info.update(status='budget_open',exhausted=True);return (),info
                        bound={r:c for r,c in zip(roles,operands) if c is not None}
                        addresses=[tuple(c['span']) for c in bound.values()]
                        if any(a<d and c<b for j,(a,b) in enumerate(addresses) for c,d in addresses[j+1:]):continue
                        try:body=lexical_frame(world,low[indices[span]],f['frame'],{r:decode(bound[r]['reference']) if r in bound else Var('@source:'+str(indices[span])+':'+r,'any') for r in roles})
                        except (Gap,ValueError,TypeError,KeyError):continue
                        if not constraints(world,body):continue
                        try:check_lexical_domains(world,low[indices[span]],{r:decode(c['reference']) for r,c in bound.items()})
                        except (Gap,ValueError,TypeError,KeyError):continue
                        if explicit_past_surface(world,low[indices[span]]):body=Form('past',(body,))
                        n=_open_source_role(body,subject,text,span)
                        options.append({'frame':f['frame'],'span':span,'roles':bound,'open_roles':missing,'meaning':encode(n)})
                    continue
                for operands in product(*domains):
                    info['checks']+=1
                    if info['checks']>limit:info.update(status='budget_open',exhausted=True);return (),info
                    # Reuse native role closure, including domain and learned
                    # action restrictions, not a new semantic predicate table.
                    refs=[decode(c['reference']) for c in operands]
                    spans=[tuple(c['span']) for c in operands]
                    if any(a<d and c<b for i,(a,b) in enumerate(spans) for c,d in spans[i+1:]):continue
                    try:
                        nodes=(lexical_frame(world,low[indices[span]],f['frame'],dict(zip(roles,refs))),)
                        for n in nodes:
                            check_lexical_domains(world,low[indices[span]],dict(n.roles))
                            if explicit_past_surface(world,low[indices[span]]):n=Form('past',(n,))
                            options.append({'frame':f['frame'],'span':span,'roles':dict(zip(roles,operands)),'open_roles':[],'meaning':encode(n)})
                    except (Gap,WorkLimit,ValueError,TypeError,KeyError):continue
            if not options:break
            lanes.append(options)
        if len(lanes)!=len(anchors):continue
        for branch in product(*lanes):
            info['checks']+=1
            if info['checks']>limit:info.update(status='budget_open',exhausted=True);return (),info
            meanings=[]
            for lane in branch:
                if 'meaning' not in lane:continue
                body=decode(lane['meaning']);span=tuple(lane['span'])
                if span in adjuncts:
                    a,b=adjuncts[span]
                    body=atom('unresolved_fragment',subject=subject,content=body,surface=text[a:b],
                              start=Number(a),end=Number(b),reason='source_predicate_modifier_scope')
                meanings.append(body)
            if not meanings:continue
            owned={subject_span,*anchors};dependencies=[]
            if start:owned.add((ts[0].start,ts[0].end))
            for b in branch:
                for v in b['roles'].values():
                    if isinstance(v,dict):
                        owned.add(tuple(v['span']));dependencies.extend(v.get('reference_sources',()))
                        k=next(i for i,t in enumerate(ts) if t.start==v['span'][0])
                        if k and low[k-1] in ARTICLE:
                            k-=1;owned.add((ts[k].start,ts[k].end))
                        if k and v.get('marker')==low[k-1]:owned.add((ts[k-1].start,ts[k-1].end))
            # Retain only local semantic roots, never project an open role or
            # unknown member as a completed proposition. Scope remains open
            # until the remaining attachments/antecedents are independently resolved.
            selected=tuple((t.start,t.end) for t in ts if any(a<=t.start and t.end<=b for a,b in owned))
            deferred=tuple((t.start,t.end) for t in ts if (t.start,t.end) not in selected)
            if coordinated and getattr(world,'situated_reading',False):
                # Unknown coordinated material remains addressable alongside
                # the known and incomplete lanes. Never make a shared PP an
                # assertion about every lane or infer the missing operation.
                runs=[];run=[];remaining={s for s in deferred if not any(a<=s[0] and s[1]<=b for a,b in adjuncts.values())}
                for token in ts:
                    span=(token.start,token.end)
                    if span in remaining and str(token).casefold() not in {',','and'}:run.append(span)
                    elif run:runs.append(run);run=[]
                if run:runs.append(run)
                for run in runs:
                    a,b=run[0][0],run[-1][1]
                    meanings.append(atom('unresolved_fragment',subject=subject,surface=text[a:b],start=Number(a),end=Number(b),reason='source_joint_attachment_open'))
            root=meanings[0] if len(meanings)==1 else Form('and',tuple(meanings))
            if not constraints(world,root):continue
            rec={'meaning':encode(root),'operations':list(branch),'controller':encode(subject),'selected':selected,'deferred':deferred,
                 'reference_sources':dependencies,'coordinated':coordinated,'asserted':False}
            # Retain explicit attachment scope and use the normal graph, not
            # the permanent world. These hypotheses cannot enter consensus.
            # If the independent lanes own all their source tokens and every
            # remainder belongs to an already opaque modified lane, the
            # conjunction itself is closed. Its sibling dependency must not
            # suppress an independently stated relation.
            covered=[(a,next((other[0] for other in anchors if other[0]>span[0]),len(text)))
                     for span,(a,b) in adjuncts.items()]
            local_scope=(coordinated and bool(adjuncts) and getattr(world,'situated_reading',False) and not dependencies
                and all(str(t).casefold() in {',','and'} or any(a<=t.start<b for a,b in covered)
                        for t in ts if (t.start,t.end) in deferred))
            c=Choice(root,False,3.+len(selected)*.2,True,text,selected,deferred,not local_scope,'activation_joint',anchors=(subject,))
            alternatives.append((c,rec))
    if not alternatives:return (),info
    choices={}
    for c,rec in alternatives:
        key=semantic_key(c.node)
        choices.setdefault(key,c);info['alternatives'].append(rec)
    info['status']='joint_native_hypothesis'
    return tuple(choices.values()),info


def predict_open_action(world, node, activation, *, limit=8):
    """Attention proposes native operations for an independently owned hole.

    The open action itself is never replaced. Native frame/role compatibility
    and shared effect dimensions define the one-hop spreading frontier. A
    predicted action or effect is not lexical evidence, an occurrence, a type
    assertion, or a fact. Unsearched alternatives remain explicitly open.
    """
    from .model import decode
    from .grounding import contract_action_options
    from .concepts import interaction
    info={'status':'open','checks':0,'alternatives':[], 'unsearched_frames':[],
          'unknown_alternative':True,'asserted':False}
    if world.chronological or not isinstance(node,Atom) or node.predicate!='unresolved_action' or not activation:return info
    roles=dict(node.roles);surface=roles.pop('surface',None)
    if not isinstance(surface,str) or not roles or any(not isinstance(v,Ref) for v in roles.values()):return info
    active={decode(r['coordinate']):r['activation'] for r in activation.get('prior_attention',())}
    frames=world.seed['frames'];prior={f:active.get(('frame',f),0.) for f in frames}
    def changes(spec):
        return {(r,d) for r,d,_ in spec.get('effects',())}|{(r,d) for r,ds in spec.get('may_change',{}).items() for d in ds}
    # Spread across native state dimensions, not English word similarity.
    axes={}
    for frame,weight in prior.items():
        if weight<.1:continue
        for role,dimension in changes(frames[frame]):
            value=roles.get(role)
            # Only a previously activated address may spread. The mere
            # existence of a frame in the seed must not create a prediction.
            if value is not None and active.get(('role',frame,role,value),0.)>0:
                axes[role,dimension]=max(axes.get((role,dimension),0.),weight*.5)
    frontier=[]
    for frame,spec in frames.items():
        if set(spec['roles'])!=set(roles):continue
        if any(world.compatibility(roles[r],k) is False for r,k in spec['roles'].items()):continue
        direct=prior[frame];spread=max((axes.get(x,0.) for x in changes(spec)),default=0.)
        if max(direct,spread)<.1:continue
        aligned=sum(active.get(('role',frame,r,v),0.) for r,v in roles.items())
        frontier.append((max(direct,spread)+aligned,frame,direct,spread))
    frontier.sort(key=lambda v:(-v[0],v[1]))
    info['unsearched_frames']=[f for _,f,_,_ in frontier[limit:]]
    info['eligible_frames']=len(frontier)
    for score,frame,direct,spread in frontier[:limit]:
        info['checks']+=1
        options=contract_action_options(world,roles,frames=(frame,),limit=limit)
        for option in (options or {}).get(frame,()):
            meaning=decode(option['meaning'])
            try:rehearsal=interaction(world,meaning)
            except (Gap,WorkLimit,ValueError,TypeError,KeyError):continue
            if rehearsal['status']=='incompatible':continue
            info['alternatives'].append({'meaning':option['meaning'],'frame':frame,'surface':surface,
                'activation':round(score,6),'direct_activation':direct,'spread_activation':spread,
                'rehearsal':rehearsal,'lexical_support':False,'asserted':False})
    if info['alternatives']:info['status']='contextual_native_hypotheses'
    return info


def _source_reference_plans(world,tokens,references,*,limit):
    """Bounded source-mention alternatives for the existing native decoder."""
    from itertools import product
    from .language import Grounder,possessive_parts
    personal={'he':'he','she':'she','him':'him','her':'her','it':'it','his':'he','its':'it','they':'they','them':'them'}
    possessive={'his','her','its'}
    quotes={'"':'"','“':'”','‘':'’',"'":"'"};closing=None;mentions=[]
    for i,token in enumerate(tokens):
        word=str(token).casefold()
        # A lexical apostrophe is not quotation scope.
        genitive=word=="'" and i and i+1<len(tokens) and str(tokens[i+1]).casefold()=='s' and tokens[i-1].end==token.start
        if not genitive and word in {*quotes,*quotes.values()}:
            if closing==word:closing=None
            elif closing is None and word in quotes:closing=quotes[word]
            continue
        if closing is None and word in personal:mentions.append((i,personal[word]))
    if not mentions:return (),False,()
    if (len(mentions)==1 and mentions[0][0]==0 and str(tokens[0]).casefold() not in possessive
            and len(references.get(mentions[0][1],()))<=limit):return (),False,()
    choices=[];size=1;g=Grounder(world);factors=[]
    for i,pronoun in mentions:
        token=tokens[i];span=(token.start,token.end);options=[]
        for ref in references.get(pronoun,()):
            owned=[]
            if str(token).casefold() not in possessive:
                options.append(({span:ref},((span,pronoun,ref),),()));continue
            for stop in range(i+2,min(len(tokens),i+6)+1):
                try:
                    _,tail,_=possessive_parts(tokens[i:stop])
                    kind=g.kind(tail)
                except (Gap,ValueError,TypeError,KeyError):continue
                nominal_span=(token.start,tokens[stop-1].end)
                for dep in references.get('@associations',()):
                    _,owner,member,_=dep
                    if owner!=ref or member not in world.entities:continue
                    entity=world.entities[member]
                    if kind not in {entity.label,entity.kind} and world.compatibility(member,kind) is not True:continue
                    owned.append(({nominal_span:member},((nominal_span,pronoun,owner),),((nominal_span,dep),)))
            options.extend(owned or [({span:ref},((span,pronoun,ref),),())])
        if not options:return (),False,()
        size*=len(options)
        choices.append(options)
        factors.append((span,pronoun,tuple(references.get(pronoun,()))))
    if size>limit:return (),True,tuple(factors)
    plans=[]
    for selected in product(*choices):
        maps={};bindings=[];dependencies=[]
        for local,bound,needed in selected:
            maps.update(local);bindings.extend(bound);dependencies.extend(needed)
        plans.append((maps,tuple(bindings),tuple(dependencies)))
    return tuple(plans),False,tuple(factors)


def complete_native_island(world,text,group,references,*,limit=8,partial=False,expand_pending=False):
    """Complement lexical search with the existing recursive native adapter.

    A matrix candidate owns its exact source island. Revisit the remaining
    source through the production composer, with a typed antecedent rather
    than substituting strings. Only non-chronological complete roots with no
    invented instance or side effects may enhance the graph. An unparsed
    prefix remains a dependency; no target question enters the decoder.
    """
    from dataclasses import replace
    from .model import Var
    from .language import Grounder,unresolved,PRONOUN,BE
    from .composition import compose
    from .grounding import resolve
    from .reasoning import free_vars
    tokens=Grounder(world).tokens(text)
    if world.chronological or not tokens or len(tokens)>96 or text.rstrip().endswith('?'):return group,{'native_reused':0,'native_attempted':0}
    def positive(node):
        if isinstance(node,Form) and node.op=='and':return tuple(p for ch in node.args for p in positive(ch))
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return positive(r['content'])
        return (node,)
    def owned_open(node,ref=None):
        # Scope belongs to the native tree. Retaining an owned hole below a
        # native scope wrapper never licenses its unwrapped content.
        if isinstance(node,Form):
            return all(owned_open(child,ref) for child in node.args)
        if isinstance(node,Atom) and node.predicate=='modal_unspecified':
            roles=dict(node.roles)
            return set(roles)=={'form','content'} and owned_open(roles['content'],ref)
        if not isinstance(node,Atom) or node.predicate not in {'unresolved_property','unresolved_action'}:return False
        roles=dict(node.roles)
        def operand(value):
            if isinstance(value,(Ref,str,Number)):return True
            # An attachment already owned by the native decoder is opaque.
            # Keep its original role/marker content without interpreting it
            # as a completed operation or a relational fact.
            if isinstance(value,Atom) and value.predicate=='unresolved_fragment' and isinstance(dict(value.roles).get('reason'),str):return True
            from .relational import contract,report
            spec=contract(world,value)
            return bool(spec and any(k in spec for k in ('returns','returns_from','member_domain','complement'))
                        and report(world,value)[0] is not False)
        # Passive voice can place the anchored surface subject in an object
        # role. Structured native nominals keep their own descriptive fields;
        # neither their completion nor a guessed lexical relation is required.
        return (isinstance(roles.get('subject'),(Ref,Atom))
                and (ref is None or any(value==ref for a in atoms(node) for _,value in a.roles))
                and all(operand(value) for value in roles.values()))
    def has_owned_description(node,ref=None):
        # Eligibility is dependency-local. A positive source sibling with an
        # owned open description is useful even when another sibling is a
        # wholly opaque attachment. This does not license a claim or remove
        # its scope: the original root remains the sole candidate.
        if owned_open(node,ref):return True
        if isinstance(node,Form):
            return any(has_owned_description(child,ref) for child in node.args)
        content=_qualified_source_content(node)
        if content is not None:return has_owned_description(content,ref)
        if isinstance(node,Atom) and node.predicate=='modal_unspecified':
            roles=dict(node.roles)
            return ({'form','content'}<=set(roles)<={'form','content','negated','shared'}
                    and has_owned_description(roles['content'],ref))
        if isinstance(node,Atom) and node.predicate=='unresolved_fragment':
            # A native operand/attachment alternative owns its nested tree.
            # Keeping that opaque governor is different from projecting its
            # content. Unknown scope still prevents every naked readout.
            roles=dict(node.roles)
            return any(has_owned_description(roles[k],ref) for k in ('content','alternative')
                       if isinstance(roles.get(k),(Atom,Form)))
        if isinstance(node,Atom) and node.predicate in {'has','state','isa','in',*world.seed['frames'],*world.seed.get('relations',{})}:
            # A known higher-order relation can own an unresolved operand.
            # Retain the complete scoped tree after native validation below;
            # no descendant is promoted merely because its parent is known.
            from .reasoning import free_vars
            fields=dict(node.roles)
            anchored=ref is None or any(value==ref for a in atoms(node) for _,value in a.roles)
            return anchored and any(isinstance(value,(Ref,Atom,Form)) and not free_vars(value)
                                    for role,value in fields.items() if role not in {'dimension','value'})
        return False
    # Narrative order belongs to the source journal. A sequence marker does
    # not require an executed episode, and cannot become an entity label.
    # Only explicit sentence-initial order markers are consumed here; no
    # causal or absolute temporal relation is fabricated.
    matrix_tokens=tokens[len(narrative_prefix(world,tokens)):]
    prefix=tuple((t.start,t.end) for t in tokens if t.start<matrix_tokens[0].start)
    def narrative(node,occ=False,ambiguous_frames=()):
        # The native adapter uses occurrence flags for completed actions.
        # Inside a descriptive island those are narrated past propositions,
        # not execution requests. Preserve all non-factive scope operators.
        if occ:
            # A same-form present/past verb cannot inherit historical force
            # merely because a sibling happened earlier. Require local
            # tense evidence; otherwise keep the original source open.
            if isinstance(node,Atom) and node.predicate in ambiguous_frames:raise Gap('narrative_tense_open')
            return Form('past',(node,))
        if isinstance(node,Atom) and node.predicate=='qualified':
            r=dict(node.roles)
            if set(r)=={'content','occurrence'}:
                content=narrative(r['content'],r['occurrence'],ambiguous_frames)
                # A non-occurrence wrapper owns its native situation scope.
                # In particular purpose/causal composition reads these exact
                # child envelopes; conversion must not flatten them away.
                return content if r['occurrence'] else atom('qualified',content=content,occurrence=False)
        if isinstance(node,Form) and node.op in {'and','contrast','because','means','after','before','purpose','while'}:
            return Form(node.op,tuple(narrative(c,False,ambiguous_frames) for c in node.args),node.var,node.domain)
        if isinstance(node,Atom) and node.predicate=='unresolved_fragment':
            # A retained source modifier owns its complete child tree. A past
            # lexical occurrence inside that opaque scope is still narration,
            # not an execution request; keep the wrapper while normalizing the
            # child instead of rejecting the whole dependency graph.
            return atom(node.predicate,**{role:narrative(value,False,ambiguous_frames)
                if role in {'content','alternative'} and isinstance(value,(Atom,Form)) else value
                for role,value in node.roles})
        return node
    generic_participants={}
    def decode_island(start,ref=None,cut=1,*,defer_matrix=False,independent=False,source_bindings=None,binding_receipt=None,source_domains=(),domain_receipt=None):
        trial=world.fork();trial.continuous_partial=partial;g=Grounder(trial);part=[t for t in matrix_tokens if t.start>=start]
        if not part:raise Gap('native_island_empty')
        if independent:trial.interpretation_refs.clear()
        if source_bindings:trial.source_reference_bindings=dict(source_bindings)
        if source_domains:
            trial._decode_open_mode=True;trial._decode_factor_domains=True;trial.joint_binding=True
            trial._decode_open_domains={d.variable:d for d in source_domains}
            trial.holes.update(trial._decode_open_domains)
        if defer_matrix:trial._defer_source_matrix=True
        if ref is not None:
            n,o=compose(g,part[cut:],text,anchor=ref) or g.anchored(ref,part[cut:],text)
        else:n,o=g.decode_words(part,text)
        if binding_receipt is not None:
            binding_receipt.update({span:ref for span,ref in (source_bindings or {}).items()
                if isinstance(ref,Ref) and f'source_reference_binding:{span[0]}:{span[1]}:{ref.sort}:{ref.name}' in trial.interpretation_refs})
        if independent:
            # Inspect actual native dependencies rather than rejecting any
            # sentence containing a pronoun. A reference in an opaque failed
            # child is not a successful binding; its source text stays in that
            # child. External discourse bindings use explicit path enumeration.
            # A successfully resolved personal reference may also refer to a
            # name introduced by this very native root. Check its actual binding
            # receipt and positive participant ownership, not pronoun proximity.
            markers=set(trial.interpretation_refs)
            generic_you=world.addressee is None and 'generic_participant:person' in markers
            fresh_names={r for r in set(trial.entities)-set(world.entities)
                         if trial.entities[r].display and trial.entities[r].kind=='entity'}
            def local_names(node):
                if isinstance(node,Form) and node.op in {'and','contrast','past'}:
                    return set().union(*(local_names(child) for child in node.args))
                content=_qualified_source_content(node)
                if content is not None:return local_names(content)
                if not isinstance(node,Atom) or node.predicate in {'qualified','unresolved_fragment','modal_unspecified'}:return set()
                from .relational import description_bearer
                heads={value if isinstance(value,Ref) else description_bearer(trial,value)
                       for _,value in node.roles
                       if isinstance(value,Ref) or isinstance(value,Atom) and value.predicate=='state_restriction'}
                return heads & fresh_names
            introduced_here=local_names(n)
            def local_binding(marker):
                phrase=marker.removeprefix('discourse:')
                if phrase not in {'he','she','him','her'}:return False
                prefix='discourse_binding:'+phrase+':'
                bindings={m for m in markers if m.startswith(prefix)}
                owned={prefix+r.sort+':'+r.name for r in introduced_here}
                return bool(bindings) and bindings<=owned
            if any(marker.startswith('meaning_reference:') or marker.startswith('discourse:')
                   and not (marker=='discourse:you' and generic_you or local_binding(marker)) for marker in markers):
                raise Gap('native_external_reference_dependency')
        if getattr(world,'situated_reading',False):
            low=[str(t).casefold() for t in part]
            ambiguous={world.forms[w] for i,w in enumerate(low) if w in world.seed.get('same_form_tenses',()) and w in world.forms and (i==0 or low[i-1]!='did')}
            n,o=narrative(n,o,ambiguous),False
        n=resolve(trial,n,occurrence=o)
        # Proper names receive their stable stream/span identity in the
        # source binder. The native adapter's temporary name allocation is
        # not a new witness or a type assertion; retain its exact address
        # through known and unresolved predicates, including scoped trees.
        fresh=set(trial.entities)-set(world.entities)
        named=fresh and all(trial.entities[r].display and trial.entities[r].kind=='entity' for r in fresh)
        def named_description_head(value):
            # A native adjective restriction describes its explicit named
            # bearer. The name still owns an address when its property is
            # unknown; an embedded complement cannot introduce that address.
            from .relational import description_bearer
            from .grounding import condition_bearer
            if not isinstance(value,Atom) or value.predicate!='state_restriction':return None
            head=description_bearer(trial,value)
            if head not in fresh or not trial.entities[head].display or trial.entities[head].kind!='entity':return None
            node=value
            while isinstance(node,Atom) and node.predicate=='state_restriction':
                roles=dict(node.roles)
                if condition_bearer(roles.get('condition'))!=roles.get('subject'):return None
                node=roles['subject']
            nested={v for a in atoms(value) for _,v in a.roles if isinstance(v,Ref) and v in fresh}
            return head if nested=={head} else None
        def introduction_support(node):
            # Collect independent positive participants before considering
            # signed siblings. A negative clause may reuse a positive
            # participant but can never provide its introduction evidence.
            if isinstance(node,Form) and node.op in {'and','contrast','past'}:
                return set().union(*(introduction_support(ch) for ch in node.args))
            content=_qualified_source_content(node)
            if content is not None:return introduction_support(content)
            if isinstance(node,Atom):
                return {v for _,v in node.roles if isinstance(v,Ref)}|{head for _,v in node.roles if (head:=named_description_head(v)) is not None}
            return set()
        supported=introduction_support(n)
        def positive_introductions(node,signed=False):
            if isinstance(node,Form):
                if node.op=='not' and not signed and len(node.args)==1:
                    return positive_introductions(node.args[0],True)
                return node.op in ({'past'} if signed else {'and','contrast','past'}) and all(positive_introductions(ch,signed) for ch in node.args)
            content=_qualified_source_content(node)
            if content is not None:return positive_introductions(content,signed)
            if not isinstance(node,Atom):return False
            for _,value in node.roles:
                if isinstance(value,Var):
                    if value not in {d.variable for d in source_domains}:return False
                    continue
                if isinstance(value,(Atom,Form)):
                    # A recursive descriptive operand does not disqualify an
                    # independently introduced matrix participant. It may not
                    # smuggle another fresh witness through a nominal, modal,
                    # or attributed scope: those retain their own binders.
                    head=named_description_head(value)
                    if head is not None:
                        if signed and head not in supported:return False
                    elif any(v in fresh for a in atoms(value) for _,v in a.roles if isinstance(v,Ref)):return False
                elif signed and value in fresh and value not in supported:return False
            return True

        # Some native constructions, including passive voice, introduce
        # their explicit operands before returning the descriptive root.
        # Return those unique source labels to the same binder as active
        # clauses. Only their own introduction axioms may be rolled back;
        # unrelated claims, scope witnesses and operation effects still fail.
        introduced={trial.entities[r].introduction for r in fresh}
        expected_claims={trial.entities[r].introduction:(atom('isa',subject=r,kind=Ref(trial.entities[r].kind,'kind')),False)
                         for r in fresh if trial.entities[r].kind!='entity'}
        ordinary=(fresh and positive_introductions(n)
            and len({trial.entities[r].label for r in fresh})==len(fresh)
            and all(trial.entities[r].label==trial.entities[r].kind or trial.entities[r].display and trial.entities[r].kind=='entity' for r in fresh)
            and all(expected_claims.get(tr)==claim for tr,claim in trial.claims.items() if tr not in world.claims))
        if partial and fresh and (named or ordinary):
            mapping={r:Ref(trial.entities[r].label,'kind') for r in fresh}
            for r in fresh:trial.entities.pop(r)
            trial.assertions=[row for row in trial.assertions if row[2] not in introduced]
            for tr in introduced:trial.claims.pop(tr,None)
            def names(value):
                if isinstance(value,Ref):return mapping.get(value,value)
                if isinstance(value,Atom):return atom(value.predicate,**{role:names(v) for role,v in value.roles})
                if isinstance(value,Form):return Form(value.op,tuple(names(v) for v in value.args),value.var,names(value.domain))
                return value
            n=names(n)
        # Native decoding updates mention recency. That is not a new entity
        # or type assertion; comparing the complete mutable Entity records
        # discarded every antecedent except the most recently mentioned one.
        same_entities=world.same_identity_registry(trial)
        allowed={d.variable for d in source_domains}
        if (o or (unresolved(n) and not partial) or free_vars(n)-allowed or not same_entities or trial.history!=world.history or trial.events!=world.events or trial.claims!=world.claims or not constraints(trial,n) or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n))):
            raise Gap('native_island_unclosed',({'meaning':encode(n),'unowned_variables':encode(tuple(free_vars(n)-allowed)),
                'identity_registry_unchanged':same_entities,'claims_unchanged':trial.claims==world.claims,
                'history_unchanged':trial.history==world.history,'events_unchanged':trial.events==world.events,
                'native_constraints':constraints(trial,n),'new_entities':encode(tuple(set(trial.entities)-set(world.entities))),
                'occurrence':o} if source_domains else {}))
        if unresolved(n):
            from .situations import grounded_subtrees
            if not any(not occ and not unresolved(root) for root,occ in grounded_subtrees(n)):
                # An owned native tree may be entirely dependent on a nominal
                # leaf. Retain it for the same convergence pass as flat roles.
                from .concept_frontier import owned_nominal_tree
                # A native open operation already owns its participants. A
                # missing lexical sense must not erase its reference domain.
                # Keep every source antecedent in the same graph; no model
                # or state is asserted by retaining this incomplete root.
                owned_operation=partial and (has_owned_description(n,ref) or bool(allowed and free_vars(n)<=allowed))
                if not owned_operation and not owned_nominal_tree(world,n,text,part):
                    raise Gap('native_island_no_closed_subtree')
        generic=tuple(dict.fromkeys(Ref(m.split(':',1)[1],'kind') for m in trial.interpretation_refs if m.startswith('generic_participant:')))
        if generic:generic_participants[semantic_key(n)]=generic
        if domain_receipt is not None:
            live={**getattr(trial,'_decode_open_domains',{}),**trial.holes}
            domain_receipt.update({v:live[v] for v in allowed&free_vars(n) if v in live})
        return n,(*prefix,*( (t.start,t.end) for t in part)) if part[0]==matrix_tokens[0] else tuple((t.start,t.end) for t in part)
    out=[];attempted=0;reused=0;failures={}
    def failed(exc):
        k=str(exc);failures[k]=failures.get(k,0)+1
    for c in group:
        result=c
        if (attempted<limit and c.lexical and not c.occurrence and not c.scope_open and c.deferred and isinstance(c.node,Atom) and c.node.predicate=='isa' and c.selected and not c.bindings and (not partial or not any(str(t).casefold() in PRONOUN|{'my','your','his','its','our','their','this','these','those'} for t in tokens))):
            start=min(a for a,b in c.selected)
            attempted+=1
            try:
                n,selected=decode_island(start)
                if semantic_key(c.node) in {semantic_key(p) for p in positive(n)}:
                    # Retain any governing prefix as an open source dependency.
                    remaining=tuple((a,b) for a,b in c.deferred if b<=start or unresolved(n))
                    if len(positive(n))>1 or len(remaining)<len(c.deferred):
                        result=replace(c,node=n,selected=selected,deferred=remaining,anchors=mention_refs(c));reused+=1
            except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:
                failed(exc)
                # The native reader may instantiate a definite subject while
                # the lexical graph already owns its conceptual handle. Reuse
                # that exact handle, never a newly invented scene witness.
                # A licensed nominal specialization can refine the original
                # classification; the relative/identity remain provisional.
                if partial and str(exc)=='native_island_unclosed' and start==tokens[0].start and attempted<limit:
                    roles=dict(c.node.roles);owner=roles.get('subject');kind=roles.get('kind')
                    low=[str(t).casefold() for t in tokens];cuts=[i for i,w in enumerate(low) if w in BE and i>1]
                    if isinstance(owner,Ref) and owner.sort=='kind' and isinstance(kind,Ref) and kind.sort=='kind' and low[0]=='the' and cuts and not world.candidates(owner.name):
                        cut=cuts[0];selected_set=set(c.selected)
                        try:
                            if not all((t.start,t.end) in selected_set for t in tokens[:cut+1]) or Grounder(world).kind(tokens[:cut],allow_label=True)!=owner.name:raise Gap('native_anchor_ownership')
                            attempted+=1;n,selected=decode_island(start,owner,cut)
                            from .nominals import shape
                            roots=positive(n);matches=[]
                            for root in roots:
                                if not isinstance(root,Atom) or root.predicate!='isa':continue
                                rr=dict(root.roles);k=rr.get('kind')
                                if rr.get('subject')!=owner or not isinstance(k,Ref) or k.sort!='kind':continue
                                sh=shape(world.seed,k.name)
                                if k==kind or sh and sh['licensed'] and not sh['blocked'] and sh['head']==kind.name:matches.append(root)
                            if len(matches)==1 and unresolved(n):
                                result=replace(c,node=n,selected=selected,deferred=tuple(dict.fromkeys((*c.deferred,(tokens[0].start,tokens[cut-1].end)))),anchors=(owner,),sense='native_owned_anchor');reused+=1
                        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as error:failed(error)
        out.append(result)
    # Full native predicate closure against an explicit source antecedent.
    # If a lexical graph candidate already exists, it remains the competing
    # hypothesis unless the full native root contains that exact root.
    pronoun=initial_pronoun=str(matrix_tokens[0]).casefold()
    if pronoun in (references or {}) and len(matrix_tokens)>1 and (not partial or
            len(references[pronoun])<=limit and not any(str(t).casefold() in PRONOUN|{'my','your','his','its','our','their','this','these','those'} for t in matrix_tokens[1:])):
        for ref in references[pronoun]:
            if attempted>=limit:break
            attempted+=1
            try:
                n,selected=decode_island(matrix_tokens[0].start,ref)
                matches=[c for c in out if c.bindings==((pronoun,ref),)]
                if matches:
                    for c in matches:
                        if semantic_key(c.node) in {semantic_key(p) for p in positive(n)} and (c.deferred or semantic_key(n)!=semantic_key(c.node)):
                            out[out.index(c)]=replace(c,node=n,selected=selected,deferred=c.deferred if unresolved(n) else (),anchors=mention_refs(c));reused+=1
                    # If the scoped root disagrees with a local proposal, do
                    # not use the parser as an uncalibrated tie-breaker.
                    continue
                open_action=owned_open(n)
                out.append(Choice(n,False,-3. if open_action else 3.+len(selected)*.55+2.,not open_action,text,selected,((selected[0][0],selected[-1][1]),) if unresolved(n) else (),False,'native_continuation',((pronoun,ref),),(ref,)));reused+=1
            except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:failed(exc)
    # Enumerate actual mention dependencies before calling the same recursive
    # native adapter. Each occurrence has its own source span: repeated "he"
    # does not silently co-refer, and a later possessive cannot make the first
    # compatible entity the owner. The native root retains every scope wrapper.
    reference_exhausted=False;factored_review=None
    if partial and references:
        plans,reference_exhausted,factors=_source_reference_plans(world,matrix_tokens,references,limit=max(0,limit-attempted))
        open_bindings=[];completed_bindings=0
        if not reference_exhausted:
            for maps,bindings,dependencies in plans:
                if attempted>=limit:reference_exhausted=True;break
                attempted+=1;used={}
                try:
                    n,selected=decode_island(matrix_tokens[0].start,independent=True,source_bindings=maps,binding_receipt=used)
                    if not used:continue
                    consumed=tuple((span,pronoun,ref) for span,pronoun,ref in bindings if span in used)
                    spans=tuple((span,pronoun,used[span]) for span,pronoun,_ in consumed)
                    needed=tuple(d for span,d in dependencies if span in used)
                    # An owned member depends on its explicit possessor even
                    # when the decoder consumes the complete nominal at once.
                    refs=tuple(dict.fromkeys((p,r) for _,p,r in consumed))
                    if not refs:continue
                    candidate=Choice(n,False,3.+len(selected)*.55,not owned_open(n),text,selected,
                        ((selected[0][0],selected[-1][1]),) if unresolved(n) else (),False,
                        'native_reference_continuation',refs,tuple(dict.fromkeys(r for _,r in refs)),
                        binding_spans=spans,reference_dependencies=needed)
                    if not any(semantic_key(c.node)==semantic_key(n) and c.bindings==candidate.bindings
                               and c.reference_dependencies==needed for c in out):
                        out.append(candidate);reused+=1
                    completed_bindings+=1
                except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:
                    failed(exc)
                    # Lack of a known ownership edge is not evidence against
                    # a possible owner. Keep that assignment explicitly open
                    # when another assignment does compose; otherwise a parse
                    # failure would become a false identity proof.
                    if str(exc)!='source_reference_role_mismatch':open_bindings.append((bindings,dependencies,str(exc)))
        if completed_bindings:
            for bindings,dependencies,reason in open_bindings:
                refs=tuple(dict.fromkeys((p,r) for _,p,r in bindings))
                fragments=tuple(atom('unresolved_fragment',subject=r,surface=text[span[0]:span[1]],
                    start=Number(span[0]),end=Number(span[1]),reason='source_reference_dependency_open')
                    for span,_,r in bindings)
                content=fragments[0] if len(fragments)==1 else Form('and',fragments)
                node=atom('unresolved_fragment',content=content,surface=text,
                          reason='source_reference_construction_open:'+reason)
                out.append(Choice(node,False,-3.,False,text,tuple((t.start,t.end) for t in matrix_tokens),
                    ((matrix_tokens[0].start,matrix_tokens[-1].end),),True,'native_reference_open',refs,
                    tuple(dict.fromkeys(r for _,r in refs)),binding_spans=bindings,
                    reference_dependencies=tuple(d for _,d in dependencies)))
        if reference_exhausted and attempted<limit:
            from .grounding import Domain
            maps={};domains=[]
            for span,pronoun,refs in factors:
                # Native category controllers and individuals are distinct
                # alternatives. A semantic role requirement belongs to Domain;
                # an entity-sort variable cannot legally stand for both.
                variable=Var('@source-reference:'+str(span[0])+':'+str(span[1]),
                             'entity' if all(r.sort=='entity' for r in refs) else 'any')
                expected='living thing' if pronoun in {'he','she','him','her'} else 'entity'
                maps[span]=variable
                domains.append(Domain(variable,text[span[0]:span[1]],expected,
                    tuple((r,1./len(refs),world.compatibility(r,expected)) for r in refs)))
            factored_review={'status':'unexpanded','domains':[{'span':list(span),'pronoun':p,
                'variable':encode(d.variable),'surface':d.label,'expected':d.expected,
                'candidates':[encode(r) for r in refs]}
                for (span,p,refs),d in zip(factors,domains)],'joint_assignments_searched':0}
            attempted+=1;retained={}
            try:
                n,selected=decode_island(matrix_tokens[0].start,independent=True,source_bindings=maps,
                    source_domains=tuple(domains),domain_receipt=retained)
                if not retained:raise Gap('native_reference_domains_unconsumed')
                out.append(Choice(n,False,-3.,True,text,selected,
                    tuple(span for span,value in maps.items() if value in retained),True,
                    'native_reference_domains',
                    binding_spans=tuple((span,p,maps[span]) for span,p,_ in factors if maps[span] in retained),
                    reference_domains=tuple(retained.values())))
                factored_review['status']='native_root_retained';factored_review['meaning']=encode(n)
                for item,domain in zip(factored_review['domains'],domains):
                    item['declared_candidates']=item['candidates']
                    item['candidates']=[encode(r) for r,_,_ in retained[domain.variable].candidates] if domain.variable in retained else []
                    item['consumed']=domain.variable in retained
                factored_review['identity_resolved']=False;factored_review['joint_satisfiability']='unverified'
                reference_exhausted=False;reused+=1
            except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:
                failed(exc);factored_review['failure']=str(exc)
                if isinstance(exc,Gap) and exc.detail:factored_review['failure_detail']=exc.detail
    # A reference dependency in a later matrix is not a dependency of
    # an explicitly addressed, independently narrated temporal subordinate.
    # Let the production composer retain that scope and defer the matrix;
    # do not bind its pronouns using an unqualified world recency guess.
    dependent=PRONOUN|{'my','your','his','her','its','our','their','this','these','those'}
    # A generic addressee inside an owned functional/activity construction
    # is resolved by that constructor to a kind, not by discourse recency.
    # Let the native parser validate it; unbound literal "you" still fails.
    if world.addressee is None:dependent=dependent-{'you','your'}
    words=[str(t).casefold() for t in matrix_tokens]
    boundary=words.index(',') if ',' in words else 0
    isolated=(words[0] in {'as','when','while'} and boundary>1 and words[1] not in {'if','though'}
              and not any(w in dependent for w in words[1:boundary])
              and any(w in dependent for w in words[boundary+1:]))
    if partial and (not out or expand_pending and any(c.deferred for c in out)) and attempted<limit:
        attempted+=1
        try:
            n,selected=decode_island(matrix_tokens[0].start,defer_matrix=isolated,independent=True)
            if out and expand_pending and not any(a.predicate=='unresolved_nominal' or
                    a.predicate=='unresolved_fragment' and str(dict(a.roles).get('reason','')).startswith('nominal_relation_')
                    for a in atoms(n)):
                raise Gap('native_pending_nominal_not_applicable')
            if isolated and not (isinstance(n,Form) and n.op=='and' and len(n.args)==2
                    and isinstance(n.args[0],Form) and n.args[0].op=='while'
                    and isinstance(n.args[1],Form) and n.args[1].op=='past'):
                raise Gap('native_independent_temporal_scope')
            if any(isinstance(v,Ref) and v.sort=='entity' and v not in world.entities for a in atoms(n) for _,v in a.roles):raise Gap('native_independent_situated_reference')
            # This provider has no discourse dependency. It may contribute an
            # explicit open native root, never an implicit missing attachment.
            from .situations import grounded_subtrees
            open_leaf=(has_owned_description(n) and not tuple(_matrix_atoms(n)) and
                       not any(not occ and not unresolved(root) for root,occ in grounded_subtrees(n)))
            candidate=Choice(n,False,-3. if open_leaf else 3.+len(selected)*.55,not open_leaf,text,selected,
                              ((selected[0][0],selected[-1][1]),) if unresolved(n) else (),False,'native_independent')
            # Completing an owned root is not a competing reading of a
            # shorter prefix. The native situation planner must independently
            # expose the exact earlier root, and every deferred span must now
            # belong to this complete native tree. Preserve its scope intact.
            from .situations import plan
            native_parts={semantic_key(root) for root,occ,_ in plan(n)[0] if not occ} if not unresolved(n) else set()
            completed=[c for c in out if c.lexical and not c.scope_open and not c.occurrence and c.deferred
                       and not c.bindings and semantic_key(c.node) in native_parts
                       and set(c.selected)<=set(selected)
                       and all(selected[0][0]<=a and b<=selected[-1][1] for a,b in c.deferred)]
            if completed:
                out=[c for c in out if c not in completed]
            if not any(semantic_key(c.node)==semantic_key(n) and not c.bindings for c in out):out.append(candidate)
            reused+=1
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:failed(exc)
    if partial:
        repaired=[]
        for c in out:
            repaired.extend(_repair_relative(world,c,limit=4))
        out=repaired
    out=[replace(c,generic_participants=generic_participants.get(semantic_key(c.node),c.generic_participants)) for c in out]
    # If budget prevents native continuation of a missing group, do not
    # silently assert uniqueness from the subset already examined.
    if ((not group or partial) and len((references or {}).get(initial_pronoun,()))>limit
            and not (factored_review and factored_review['status']=='native_root_retained')):
        return (),{'native_reused':0,'native_attempted':attempted,'native_completion_exhausted':True,
                   'native_failures':failures,**({'native_reference_domains':factored_review,
                   'native_reference_exhausted':True} if factored_review else {})}
    return tuple(out),{'native_reused':reused,'native_attempted':attempted,'native_failures':failures,
                       **({'native_reference_domains':factored_review} if factored_review else {}),
                       **({'native_reference_deferred':True} if factored_review and factored_review['status']=='native_root_retained' else {}),
                       **({'native_reference_exhausted':True} if reference_exhausted else {})}



def continue_in_context(world,text,groups,*,limit=64):
    """Use the same native decoder inside each *retained* descriptive path.

    A context-dependent candidate is valid only in the prefix in which it was
    decoded. All viable prefixes must be covered; no beam/pruning converts a
    missing interpretation into certainty. Only a missing local candidate calls
    this fallback. No query, permanent learning, or chronological execution.
    """
    from dataclasses import replace
    from .language import unresolved
    from .reasoning import free_vars
    from .language import Grounder
    info={'status':'not_applicable','checks':0,'prefix_paths':0}
    if world.chronological or not groups or not all(groups) or limit<2:return (),info
    if not any(len(g)>1 or any(c.deferred or c.context_paths for c in g) for g in groups):return (),info
    # Restrict reuse to a bounded, positive descriptive context. Never admit an
    # unresolved sense, occurrence, or disputed alternative just to parse more.
    if any(c.occurrence or c.scope_open or not c.lexical for g in groups for c in g):return (),info
    prefix=solve(world,groups,limit=limit)
    paths=prefix['ranked'];info['prefix_paths']=len(paths)
    if prefix['exhausted'] or prefix['pending_hypotheses'] or not paths or len(paths)>8:return (),{**info,'status':'prefix_open'}
    # A complete source-owned parse is required from each path. A missing
    # branch is not evidence in favour of the other branches.
    owned=tuple((t.start,t.end) for t in Grounder(world).tokens(text))
    out={}
    for path in paths:
        info['checks']+=1
        try:
            view=fork_graph(world,path)
            refs=reference_hints(view,[(c,) for c in path['choices']])
            # Forks contain only the source prefix. The ordinary native
            # decoder can now see attested identities and typed relations.
            candidates,diag=complete_native_island(view,text,(),refs,limit=8,partial=True)
            candidates=[c for c in candidates if not c.occurrence and c.lexical and not c.scope_open and not c.deferred and not unresolved(c.node) and not free_vars(c.node) and set(c.selected)==set(owned) and constraints(world,c.node)]
            if not candidates or diag.get('native_completion_exhausted'):raise Gap('context_decode_open')
            sig=path_signature(path['choices'])
            for c in candidates:
                # Do not replicate an identical candidate across branches.
                k=replace(c,sense='native_context_continuation',context_paths=())
                out.setdefault(k,[]).append(sig)
            if len(out)>8:raise WorkLimit('context_continuation_budget')
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:
            return (),{**info,'status':'context_open','failure':str(exc)}
    result=tuple(replace(c,context_paths=tuple(dict.fromkeys(sigs))) for c,sigs in out.items())
    return result,{**info,'status':'context_composed','candidates':len(result)}


def connected_search(world,text,*,observed_after=(),limit=512):
    """Use the existing lexical anchors to populate an ordered native chart."""
    units=split_units(text);groups=[];diagnostics=[];open_units=[]
    if len(units)>32:raise Gap('graph_group_budget')
    for unit in units:
        group,exhausted,diag=propose_unit(world,unit);diagnostics.append(diag)
        if exhausted:return {'status':'exhausted','winner':None,'ranked':[],'attempted':0,'exhausted':True,'support_verified':False,'units':diagnostics}
        if not group:open_units.append(unit)
        groups.append(group)
    res=solve(world,groups,observed_after=observed_after,limit=limit)
    res.update(units=diagnostics,open_units=open_units)
    # No temporal bridge across an unparsed event unit. A missing unit might
    # change the very state used to rank a later interpretation.
    if world.chronological and open_units and any(c.occurrence for g in groups for c in g):
        res.update(winner=None,status='open_temporal_continuity')
    if res['winner']:
        try:fork_graph(world,res['winner'])
        except (Gap,WorkLimit,ValueError,TypeError,KeyError) as exc:res.update(winner=None,status='native_audit_withheld',audit_error=str(exc))
    return res


def fork_graph(world,graph,*,assumptions=(),descriptive_partial=False):
    """Materialize only the selected path, then authenticate native writes.
    Proofs in this fork assume the graph; they are not source verification.
    """
    trial=world.fork()
    from .situations import admit_source_meaning
    if descriptive_partial and (world.chronological or any(c.occurrence or c.scope_open or (not c.lexical and not _owned_open_matrix(c)) for c in graph['choices'])):
        raise Gap('partial_graph_occurrence')
    for i,c in enumerate(graph['choices']):
        if descriptive_partial and (not c.lexical or c.scope_open):
            # Keep the exact path's identity registry, but do not admit a
            # guessed operation, unresolved scope or any of its effects.
            continue
        trial.step+=1;trial.input_id=f'hypothetical:graph:{i}';trial.interpretation_refs.clear();trial.holes.clear()
        gaps=[atom('unresolved_fragment',surface=c.source[a:b],start=Number(a),end=Number(b),reason='meaning_search_attachment') for a,b in c.deferred]
        root=Form('and',(atom('qualified',content=c.node,occurrence=c.occurrence),*gaps)) if gaps else c.node
        admit_source_meaning(trial,root,c.source,set(trial.entities),c.occurrence and not gaps)
    for (r,d),v in (() if descriptive_partial else graph['delta'].items()):
        if d=='*' or v is None:continue
        if {x for x,_ in trial.values(r,d,trial.step)}!={v}:raise Gap('graph_delta_replay_mismatch')
    if not verify_transitions(trial)['valid']:raise Gap('graph_native_audit')
    # Only explicitly proposed unresolved nominal relationships are allowed.
    allowed=set()
    from .nominals import shape
    for c in graph['choices']:
        for n in atoms(c.node):
            for _,r in n.roles:
                if isinstance(r,Ref) and r.sort=='kind':
                    sh=shape(world.seed,r.name)
                    if sh and not sh['blocked'] and not sh['licensed'] and world.compatibility(r,sh['head']) is not True:allowed.add(atom('isa',subject=r,kind=Ref(sh['head'],'kind')))
    if any(p not in allowed for p in assumptions):raise Gap('unproposed_graph_premise')
    for p in assumptions:
        trial.step+=1;trial.input_id='hypothetical:graph-premise';trial.admit(p,'Hypothetical nominal premise.')
    return trial


def consensus_projection(world,groups,graph,*,exhausted_units=(),limit=512,progressive=False,convergence=False,source_rows=(),recursive_scope=False):
    """One descriptive source view, not the union of preferred provider worlds.

    Agreement is per source unit across all retained paths, including pending
    lexical senses. A source hole, unsearched branch or scoped ambiguity is
    never resolved by a score. Closed and partial evidence are separate;
    partial evidence is an explicit working hypothesis, not a learning record.
    """
    from .language import unresolved
    from .reasoning import free_vars
    from .situations import grounded_subtrees
    groups=tuple(tuple(g) for g in groups);blocked=set(exhausted_units)
    rows=[{'unit':i,'status':'open','alternatives':len(g),'common':[], 'closed':False} for i,g in enumerate(groups)]
    from .concept_frontier import ConceptFrontier
    concepts=ConceptFrontier(world,groups,blocked,limit=min(limit,128),continuous=not graph['exhausted'] and bool(graph['ranked'] or graph['pending_hypotheses'])) if progressive and not world.chronological else None
    from .semantic_convergence import SemanticConvergence
    converger=SemanticConvergence(concepts,limit=min(limit,128)) if convergence and concepts else None
    def parts(n):
        if recursive_scope and isinstance(n,Form) and n.op in {"forall","exists"}:
            from .scope_frontier import scoped_parts
            return {semantic_key(p):p for p in scoped_parts(n)}
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return parts(r['content'])
        if isinstance(n,Form) and n.op=='and':return {k:v for child in n.args for k,v in parts(child).items()}
        if unresolved(n):
            return {k:v for child,occ in grounded_subtrees(n) if not occ and child!=n for k,v in parts(child).items()}
        if free_vars(n) or any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(n)):return {}
        return {semantic_key(n):n}
    def project(ids,result,detached=False):
        if result['exhausted']:return
        paths=result['ranked']+result['pending_hypotheses']
        if not paths:return
        eliminated_by_unit={};conflicted=set()
        if converger and not detached:
            # Filter whole surviving paths, never independently choose an
            # incompatible meaning at two different source units.
            constraints_by_index={}
            for j,i in enumerate(ids):
                choices=list(dict.fromkeys(p['choices'][j] for p in paths))
                surviving,rejected=converger.review(i,choices)
                if rejected:
                    eliminated_by_unit[i]=rejected
                    if surviving:constraints_by_index[j]=set(surviving)
                    else:conflicted.add(i)
            filtered=[p for p in paths if all(p['choices'][j] in allowed for j,allowed in constraints_by_index.items())]
            if filtered and not conflicted and not converger.exhausted:paths=filtered
            elif eliminated_by_unit:
                # Independent statements remain usable, but no reference
                # selection is certified when the joint path set is empty.
                conflicted.update(eliminated_by_unit)
                for j,i in enumerate(ids):
                    if any(p['choices'][j].bindings for p in paths):conflicted.add(i)
        for j,i in enumerate(ids):
            choices=list(dict.fromkeys(p['choices'][j] for p in paths))
            row=rows[i];row['alternatives']=len(choices)
            # Readouts must use the same surviving source interpretations as
            # consensus, not an earlier unfiltered bag of parser candidates.
            row['retained_interpretations']=[{'meaning':encode(c.node),
                'bindings':[(p,encode(r)) for p,r in c.bindings],
                'sense':c.sense,'lexical':c.lexical,'scope_open':c.scope_open} for c in choices]
            if i in conflicted:row['status']='type_conflict';continue
            if i in blocked or any(c.occurrence or not c.lexical or c.scope_open for c in choices):continue
            # An intervening unknown unit can own a missing antecedent. Do
            # not certify a binding selected merely by detaching the island.
            if detached and any(c.bindings or c.context_paths for c in choices):continue
            eliminated=eliminated_by_unit.get(i,[])
            try:
                if concepts:
                    choices=[concepts.choice(i,c) for c in choices]
                    maps=[parts(concepts.rewrite(i,c.node,opaque=True)[0]) for c in choices]
                else:maps=[parts(c.node) for c in choices]
            except WorkLimit:continue
            common={k:v for k,v in maps[0].items() if all(k in m for m in maps[1:])}
            implied=converger.common_types(i,choices,common) if converger else {}
            common.update(implied)
            if not common:row['status']='ambiguous' if len(choices)>1 else 'open';continue
            row['common']=[encode(n) for n in common.values()]
            row['closed']=not eliminated and not (eliminated_by_unit and any(c.bindings for c in choices)) and all(not c.deferred and not c.context_paths and not unresolved(c.node) for c in choices) and len({semantic_key(c.node) for c in choices})==1
            # A syntactically complete tree can still own ungrounded operands.
            from .relational import description_report
            if row['closed'] and any(description_report(world,n)[0] is not True for n in common.values()):
                row['closed']=False
            # A closed continuation cannot depend on an open antecedent.
            if row['closed'] and any(c.bindings for c in choices):
                row['closed']=all(all(any(rows[ids[k]]['closed'] and ref in mention_refs(path['choices'][k]) for k in range(j))
                    for _,ref in path['choices'][j].bindings) for path in paths)
            if row['closed'] and any(c.reference_dependencies for c in choices):
                row['closed']=all(all(any(rows[ids[k]]['closed'] and
                    any((owner,member,semantic_key(root))==(a,b,key) for owner,member,root in _reference_associations(path['choices'][k].node))
                    for k in range(j)) for _,a,b,key in path['choices'][j].reference_dependencies) for path in paths)
            row['status']='closed_agreement' if row['closed'] else 'partial_agreement'
    # Use complete paths only when they really cover the document. Otherwise
    # keep bounded independent regions; never pass observations across holes.
    if all(groups) and not blocked and not graph['exhausted'] and (graph['ranked'] or graph['pending_hypotheses']):
        project(list(range(len(groups))),graph)
    else:
        start=0
        for i in range(len(groups)+1):
            if i==len(groups) or not groups[i] or i in blocked:
                if start<i:
                    local=solve(world,groups[start:i],limit=limit)
                    if local['exhausted'] or not (local['ranked'] or local['pending_hypotheses']):
                        # A global budget/conflict is not evidence against
                        # independent source islands. Never guess references.
                        for k in range(start,i):
                            if not any(c.bindings for c in groups[k]):project([k],solve(world,[groups[k]],limit=limit),detached=True)
                    else:project(list(range(start,i)),local,detached=start>0)
                start=i+1
    # Materialize only descriptive evidence. Chronological hypotheses must
    # remain in the sparse simulator: no event or state replay from consensus.
    working=world.fork();closed=world.fork();errors=[]
    if not world.chronological:
        from .model import decode
        for row,g in zip(rows,groups):
            if not row['common']:continue
            nodes=[decode(n) for n in row['common']]
            root=nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))
            def admit(view):
                trial=view.fork();trial.step+=1;trial.input_id=f'hypothetical:consensus:{row["unit"]}'
                trial.interpretation_refs.clear();trial.holes.clear();trial.admit(root,g[0].source)
                return trial
            try:
                candidate=admit(working)
                strict=admit(closed) if row['closed'] else closed
                working,closed=candidate,strict
            except (Gap,WorkLimit,TypeError,ValueError,KeyError) as exc:
                row['status']='native_admission_withheld';row['closed']=False;errors.append({'unit':row['unit'],'reason':str(exc)})
    projection={'units':rows,'working_world':working,'closed_world':closed,'errors':errors,
            'source_complete':bool(rows) and all(r['closed'] for r in rows) and not world.chronological,
            'support_verified':False,'committed':False,
            **({'concept_dependencies':list(concepts.dependencies.values()),'concept_checks':concepts.attempted,'concept_budget_exhausted':concepts.exhausted} if concepts else {})}
    if converger:
        projection['fragment_convergence']=converger.fragment_dependencies(source_rows,projection)
        projection['semantic_convergence']=converger.receipts
        projection['convergence_checks']=converger.checks
        projection['convergence_exhausted']=converger.exhausted
    return projection


def _repair_relative(world,choice,*,limit=4):
    """Reuse the frame search on a native, explicitly anchored relative hole.

    Preserve the original open fragment and exact source offsets. A lexical
    relation with an opaque concept operand needs no invented type edge.
    Different compatible repairs remain separate choices, never a union.
    """
    from dataclasses import replace
    from .language import Grounder,PRONOUN
    from .situations import qualified
    if choice.scope_open or choice.occurrence or not choice.lexical:return [choice]
    def holes(n):
        if isinstance(n,Form) and n.op=='and':
            for c in n.args:yield from holes(c)
        elif isinstance(n,Atom):
            r=dict(n.roles)
            if n.predicate=='qualified' and set(r)=={'content','occurrence'} and r['occurrence'] is False:yield from holes(r['content'])
            elif n.predicate=='unresolved_fragment' and r.get('reason','').startswith('relative:') and isinstance(r.get('subject'),Ref):yield n
    found=list(holes(choice.node))
    if len(found)!=1:return [choice]
    r=dict(found[0].roles);g=Grounder(world);tokens=g.tokens(choice.source);fragment=g.tokens(r['surface'])
    low=[str(t).casefold() for t in tokens];wanted=[str(t).casefold() for t in fragment]
    matches=[i for i in range(len(low)-len(wanted)+1) if low[i:i+len(wanted)]==wanted]
    if len(matches)!=1 or not wanted or wanted[0] not in world.forms:return [choice]
    # A scope-bearing tail is not an independent nominal attachment.
    if set(wanted)&(SCOPE|{'and','or','but'}|set(world.seed['modal_forms'])|PRONOUN):return [choice]
    begin=matches[0];cuts=[i for i in range(2,len(wanted)) if wanted[i] in {'to','between','of','with','by','from','in','on','at','for'}]+[len(wanted)]
    if len(cuts)>limit:return [choice]
    candidates={}
    for cut in cuts:
        a,b=tokens[begin].start,tokens[begin+cut-1].end
        piece=choice.source[a:b]
        raw=search(world,piece,_proposals=True,_graph=True,_reference_hints={},_ordered_lexical=True,_anchor=r['subject'])
        if raw['exhausted']:return [choice]
        for p in raw['proposals']:
            if not p.lexical_support or p.scope_open or p.occurrence or not isinstance(p.node,Atom) or p.node.predicate not in world.seed['frames'] or set(p.indices)!=set(range(len(raw['tokens']))):continue
            if not constraints(world,p.node):continue
            candidates.setdefault(semantic_key(p.node),(p.node,a,b))
    if not candidates:return [choice]
    # If a full native reading and an opaque compound reading disagree on
    # the operand, retain both. A relation is partial until the hole closes.
    from .language import unresolved
    for node,a,b in list(candidates.values()):
        trial=world.fork();gg=Grounder(trial)
        try:
            native,occ=gg.anchored(r['subject'],gg.tokens(choice.source[a:b]),choice.source[a:b])
            if not occ and not unresolved(native) and isinstance(native,Atom) and native.predicate==node.predicate and trial.entities==world.entities and constraints(world,native):candidates.setdefault(semantic_key(native),(native,a,b))
        except (Gap,WorkLimit,TypeError,ValueError,KeyError):pass
    return [replace(choice,node=Form('and',(choice.node,qualified(node))),anchors=mention_refs(choice),deferred=tuple(dict.fromkeys((*choice.deferred,(tokens[begin].start,tokens[begin+len(wanted)-1].end))))) for node,_,_ in candidates.values()]


def discourse_weights(world, choices, *, attention=None):
    """Read the same pre-question activation used by graph composition."""
    from .model import decode
    if attention is None:
        active={}
        for c in choices:active=_attend(active,_direct_attention(c))
    else:active={decode(row['coordinate']):row['activation'] for row in attention}
    weights=[(r,w) for r,w in active.items() if isinstance(r,Ref) and r.sort in ({'kind','entity'} if getattr(world,'situated_reading',False) else {'kind'}) and world.compatibility(r,'person') is not True]
    if getattr(world,'situated_reading',False):
        owned={r for c in choices for r in mention_refs(c)}
        weights=[(r,w) for r,w in weights if r in owned]
    total=sum(w for _,w in weights)
    return [(r,w/total) for r,w in weights] if total else []


def pragmatic_paths(graph,count,*,limit=16):
    """Read path weights fixed during native composition, before any question.

    Scores are heuristic; all surviving paths remain available to verification.
    """
    from math import exp
    paths=graph['ranked']+graph['pending_hypotheses']
    if graph['exhausted'] or not paths or len(paths)>limit or any(len(p['choices'])!=count for p in paths):return []
    scores=[p['score'] for p in paths]
    peak=max(scores);weights=[exp(s-peak) for s in scores];total=sum(weights)
    return [(p,w/total) for p,w in zip(paths,weights)]


def shared_native_term(world, terms, *, limit=128):
    """Bounded structural meet of native descriptions, NOT an entailment rule.

    Keep exact common terms; intersect positive conjunctions at the same
    address. A restrictor's head is never a global assertion. Only declared
    descriptive operand roles and the native restrictor permit partial descent.
    Other scope operators (including OR, NOT, modality and quantifiers) are
    opaque unless the whole term agrees. Repeated ambiguous siblings are not
    paired arbitrarily. Identical open fragments stay open in the returned tree.
    No lexical rules, new bindings, world writes, or proof obligations here.
    """
    terms=tuple(terms)
    if not terms:return None
    remaining=limit
    def spend(n=1):
        nonlocal remaining
        remaining-=n
        if remaining<0:raise WorkLimit('shared_description_budget')
    def scope_role(n):
        if not isinstance(n,Atom):return None
        roles=dict(n.roles)
        if n.predicate=='restricted' and set(roles)=={'subject','content'}:return 'content'
        spec=world.seed['frames'].get(n.predicate,{})
        if spec.get('stative') and spec.get('describe_nested') and not spec.get('effects') and 'content' in roles:return 'content'
        return None
    def signature(n):
        role=scope_role(n)
        return (n.predicate,tuple((r,semantic_key(v)) for r,v in n.roles if r!=role)) if role else None
    def conjunction(n):
        spend()
        if isinstance(n,Form) and n.op=='and':
            return [p for c in n.args for p in conjunction(c)]
        return [n]
    def meet(values):
        spend(len(values))
        first=values[0];keys=[semantic_key(v) for v in values]
        if all(k==keys[0] for k in keys):return first
        # Intersect AND children, never descend through other scope operators.
        if any(isinstance(v,Form) and v.op=='and' for v in values):
            maps=[{semantic_key(c):c for c in conjunction(v)} for v in values]
            exact=[k for k in maps[0] if all(k in m for m in maps[1:])]
            out=[maps[0][k] for k in exact]
            # Same role address, unique remaining child per branch. Exact
            # matches are consumed first; no arbitrary Cartesian matching.
            groups=[]
            for m in maps:
                grouped={}
                for k,v in m.items():
                    if k in exact:continue
                    sig=signature(v)
                    if sig is not None:grouped.setdefault(sig,[]).append(v)
                groups.append(grouped)
            for sig,children in groups[0].items():
                if len(children)!=1 or any(len(g.get(sig,()))!=1 for g in groups[1:]):continue
                common=meet(tuple(g[sig][0] for g in groups))
                # A weakened head alone isn't a proposition in a conjunction.
                if isinstance(common,(Atom,Form)):out.append(common)
            out=list({semantic_key(n):n for n in out}.values())
            return None if not out else out[0] if len(out)==1 else Form('and',tuple(out))
        # A bare reference and its scoped descriptions share only the head.
        if all(isinstance(v,Ref) or isinstance(v,Atom) and v.predicate=='restricted' and set(dict(v.roles))=={'subject','content'} for v in values):
            heads=tuple(v if isinstance(v,Ref) else dict(v.roles)['subject'] for v in values)
            if any(semantic_key(h)!=semantic_key(heads[0]) for h in heads[1:]):return None
            if any(isinstance(v,Ref) for v in values):return heads[0]
        sig=signature(first)
        if sig is None or any(signature(v)!=sig for v in values[1:]):return None
        role=scope_role(first);roles=dict(first.roles)
        child=meet(tuple(dict(v.roles)[role] for v in values))
        if child is None:
            return roles['subject'] if first.predicate=='restricted' else None
        if first.predicate=='restricted' and not isinstance(child,(Atom,Form)):return roles['subject']
        return atom(first.predicate,**{**roles,role:child})
    try:
        result=meet(terms)
        if isinstance(result,(Atom,Form)) and not constraints(world,result):return None
        return result
    except WorkLimit:return None


def pragmatic_source_paths(graph,count,consensus,*,limit=16):
    """One source-only path selection for readout and structural projection."""
    from .model import decode
    if consensus.get('convergence_exhausted') or consensus.get('concept_budget_exhausted'):return []
    receipts=consensus.get('semantic_convergence',())
    if any(r['status'] in {'all_conflict','disputed_evidence'} for r in receipts):return []
    rejected={}
    for r in receipts:
        if r['status']=='converged':
            rejected.setdefault(r['unit'],set()).update((semantic_key(decode(x['meaning'])),tuple((p,decode(ref)) for p,ref in x['bindings'])) for x in r['rejected'])
    if rejected:
        def survives(p):
            return len(p['choices'])==count and all((semantic_key(p['choices'][i].node),p['choices'][i].bindings) not in keys for i,keys in rejected.items())
        graph={**graph,**{k:[p for p in graph[k] if survives(p)] for k in ('ranked','pending_hypotheses')}}
    return pragmatic_paths(graph,count,limit=limit)


def discourse_frontier(world,groups,graph,*,limit=16):
    """Source-addressed reference dependencies, not new instance facts.

    Retain a continuation across open units as a conditional hypothesis.
    Unseen antecedents have unmeasured weight, never zero probability.
    """
    from .language import Grounder, unresolved
    from .reasoning import free_vars
    indices=tuple(graph.get('source_indices',()))
    if world.chronological or not indices or graph['exhausted']:return []
    paths=pragmatic_paths(graph,len(indices),limit=limit)
    if not paths:return []
    rows=[]
    for j,i in enumerate(indices):
        if not any(p['choices'][j].bindings for p,_ in paths):continue
        alternatives={};unknown=0.
        for p,mass in paths:
            c=p['choices'][j]
            if (not c.bindings or c.occurrence or not c.lexical or c.scope_open or c.deferred
                    or c.context_paths or c.description_parent is not None or unresolved(c.node) or free_vars(c.node)):
                unknown+=mass;continue
            owners=[];gaps=set();ambiguous=False
            for pronoun,ref in c.bindings:
                prior=[(indices[k],v) for k,v in enumerate(p['choices'][:j]) if ref in mention_refs(v)]
                if not prior:ambiguous=True;break
                introductions=[]
                for k,v in prior:
                    ts=Grounder(world).tokens(v.source);low=[str(t).casefold() for t in ts]
                    label=ref.name.split()
                    for at in range(len(ts)-len(label)):
                        if low[at] in {'a','an','another'} and low[at+1:at+1+len(label)]==label:
                            span=(ts[at].start,ts[at+len(label)].end)
                            if any(a>=span[0] and b<=span[1] for a,b in v.selected):introductions.append((k,span))
                # Repeated introductions of the same kind need distinct
                # instances. Do not use their collapsed handle as evidence.
                if len(introductions)>1:ambiguous=True;break
                # A pronoun is a dependent mention, not a fresh anchor.
                # Keep the original source address and intervening gaps.
                direct=[k for k,v in prior if ref not in {r for _,r in v.bindings}]
                if not direct:ambiguous=True;break
                owner=direct[-1];chain=[k for k,v in prior if k>=owner]
                owners.append({'pronoun':pronoun,'referent':encode(ref),'unit':owner,'mention_chain':chain,
                    'introductions':[{'unit':k,'span':span} for k,span in introductions]})
                gaps.update(k for k in range(owner,i) if not groups[k] or any(v.scope_open or v.deferred or not v.lexical or unresolved(v.node) for v in groups[k]))
            if ambiguous:unknown+=mass;continue
            key=(semantic_key(c.node),c.bindings,tuple((v['pronoun'],v['unit']) for v in owners))
            a=alternatives.setdefault(key,{'meaning':encode(c.node),'antecedents':owners,'open_units':sorted(gaps),'weight':0.})
            a['weight']+=mass
        rows.append({'unit':i,'alternatives':sorted(alternatives.values(),key=lambda a:-a['weight']),
            'unknown_retained_weight':unknown,'unobserved_antecedent_weight':None,'committed':False})
    return rows


def contextual_readout(world,query,consensus,source_rows,*,source_group=None):
    """Exact native continuation under an explicitly open reference."""
    from .model import decode
    from .language import unresolved
    from .reasoning import free_vars
    from .concept_frontier import positive
    if unresolved(query) or not constraints(world,query):return None
    key=semantic_key(query);opposites={semantic_key(Form('not',(query,)))}
    if isinstance(query,Form) and query.op=='past':opposites.add(semantic_key(Form('past',(Form('not',(query.args[0],)),))))
    query_predicates={n.predicate for n in atoms(query)}
    for u in source_rows:
        # An unresolved, potentially opposing clause is not harmless filler.
        # A negative operator governing the same native operation is a
        # relevance blocker even if exact identity cannot yet be recovered.
        from .language import Grounder
        words={str(t).casefold() for t in Grounder(world).tokens(u['text'])}
        if words & {'not','never','no','neither','nor'} and any(world.forms.get(w) in query_predicates or w in {'has','had','have'} and 'has' in query_predicates for w in words):return None
        for a in u['alternatives']:
            if a['provider']!='native_graph' or not a.get('lexical') or a.get('scope_open'):continue
            if any(semantic_key(n) in opposites for n in positive(decode(a['content']))):return None
    # Reuse native structural matching for source-owned activation hypotheses.
    # Only a fully bound single matrix contract with a unique counted source
    # controller is readable here; uncertain coordinated attachment remains
    # inspectable but does not become a conversational assertion.
    from .model import Var
    from .reasoning import match
    variables=free_vars(query)
    base=query.args[0] if isinstance(query,Form) and query.op=='past' else query
    if source_group is not None and isinstance(base,Atom) and (not variables or len(variables)==1 and next(iter(variables)).name=='answer'):
        q=query
        if variables:
            v=next(iter(variables));r=dict(base.roles)
            if v not in r.values() or v.sort not in {'entity','kind','any'}:return None
            q=atom(base.predicate,**{k:Var(v.name,'any') if value==v else value for k,value in r.items()})
            if isinstance(query,Form):q=Form('past',(q,))
        joint_hits=[]
        for src in source_rows:
            joint=src.get('source_activation',{}).get('joint',{})
            aa=joint.get('alternatives',())
            if not aa or joint.get('exhausted') or len(aa)!=1:continue
            a=aa[0];owners=a['reference_sources'];n=decode(a['meaning'])
            if not constraints(world,n):continue
            if a['coordinated'] or len(owners)!=1 or owners[0].get('count_hypothesis',0)<=1:continue
            owner=owners[0];ref=decode(a['controller']);label=decode(owner['member_kind']).name.split()[-1] if 'member_kind' in owner else ref.name.split()[-1]
            if ref!=source_group:continue
            # A repeated introduction or competing count is not one group.
            addresses={(r['index'],tuple(m['span'])) for r in source_rows for m in r.get('source_activation',{}).get('mentions',()) if m.get('count_hypothesis',0)>1 and decode(m['reference']).name.split()[-1]==label}
            if addresses!={(owner['unit'],tuple(owner['span']))}:continue
            # A counted mention under negation, modality, reported or
            # hypothetical scope is not a usable independent antecedent.
            source=source_rows[owner['unit']]['text']
            words={str(t).casefold() for t in Grounder(world).tokens(source)}
            reports={f for sp in world.seed.get('clause_frames',{}).values() for f in sp['forms']}
            if words&(SCOPE|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|reports|{'or','but','fiction','story','dream','imagine','suppose','"',"'",'“','”','‘','’'}):continue
            b=match(q,n)
            if b is not None:joint_hits.append((src,a,b))
        if len(joint_hits)==1:
            src,a,b=joint_hits[0]
            return {'status':'probable','answer_status':'supported','evidence_level':'conditional_reference_hypothesis',
                    'reason':'joint_source_activation','support_verified':False,'committed':False,
                    'bindings':[{v.name:encode(x) for v,x in b.items()}] if b else [],
                    'query_meaning':encode(query),'source_units':sorted({src['index'],*(x['unit'] for x in a['reference_sources'])}),
                    'reference_dependencies':a['reference_sources'],'unresolved_spans':a['deferred'],
                    'interpretation':{'unobserved_antecedent_weight':None,'candidate':a}}
    if variables and (len(variables)!=1 or next(iter(variables)).name!='answer'
                      or next(iter(variables)).sort not in {'entity','kind','any'}):return None
    hits=[]
    for row in consensus.get('discourse_frontier',()):
        alternatives=row['alternatives']
        if not alternatives:continue
        a=alternatives[0]
        if not a['open_units'] or a['weight']<.8 or a['weight']-max(row['unknown_retained_weight'],alternatives[1]['weight'] if len(alternatives)>1 else 0.)<.35:continue
        binding=match(query,decode(a['meaning']))
        if binding is None:continue
        hits.append((row,a,binding))
    if len(hits)!=1:return None
    row,a,binding=hits[0]
    return {'status':'probable','answer_status':'supported','evidence_level':'conditional_reference_hypothesis',
        'reason':'retained_context_across_open_units','support_verified':False,'committed':False,
        'bindings':[{v.name:encode(value) for v,value in binding.items()}] if binding else [],'query_meaning':encode(query),'source_units':sorted({row['unit'],*(k for v in a['antecedents'] for k in v['mention_chain'])}),
        'reference_dependencies':a['antecedents'],'open_units':a['open_units'],
        'interpretation':{'weight_model':'conditional_on_retained_source_paths','weight':a['weight'],
            'unobserved_antecedent_weight':None,'alternatives':row['alternatives']}}


def description_address(world,node):
    """A positive native relation with an explicitly restricted operand."""
    if not isinstance(node,Atom):return None
    spec=world.seed['frames'].get(node.predicate,{})
    roles=dict(node.roles);value=roles.get('content')
    if not spec.get('stative') or not spec.get('describe_nested') or spec.get('effects') or not isinstance(value,Atom) or value.predicate!='restricted':return None
    r=dict(value.roles)
    if set(r)!={'subject','content'} or not isinstance(r['subject'],Ref):return None
    return (node.predicate,tuple((k,v) for k,v in node.roles if k!='content'),r['subject']),r['content']


def enrich_description(world,original,continuation):
    """Join two conditions at the same owned address, never flatten scope."""
    a=description_address(world,original);b=description_address(world,continuation)
    if not a or not b or a[0]!=b[0]:return None
    key,body=a;other=b[1]
    from .concept_frontier import positive
    clauses=list({semantic_key(n):n for n in (*positive(body),*positive(other))}.values())
    # Opposed explicit conditions are a dispute, not a new settled model.
    keys={semantic_key(n) for n in clauses}
    if any(semantic_key(Form('not',(n,))) in keys for n in clauses):return None
    # Single-valued native states cannot describe one simultaneous bearer at
    # two incompatible values. Preserve competing clauses rather than merge.
    values={}
    for n in clauses:
        if not isinstance(n,Atom) or n.predicate!='state':continue
        r=dict(n.roles);address=(r.get('subject'),r.get('dimension'))
        if address in values and values[address]!=r.get('value'):return None
        values[address]=r.get('value')
    pred,roles,head=key
    root=atom(pred,**dict(roles),content=atom('restricted',subject=head,content=clauses[0] if len(clauses)==1 else Form('and',tuple(clauses))))
    return root if constraints(world,root) else None


def continue_shared_description(world,text,group,groups,*,limit=64):
    """Bind a definite nominal to a unique retained scoped description.

    Keep the unresolved attachment path. Source-local evidence is not a global
    statement about a kind and never licenses a lexical synonym or a fact.
    The decoder supplies the new predicate; only its ownership changes.
    """
    from dataclasses import replace
    from .language import Grounder,unresolved
    from .reasoning import free_vars
    from .reading import open_attachment
    info={'status':'not_applicable','checks':0}
    if world.chronological or not groups or not all(groups) or not group or limit<4:return group,info
    if not any(any(a.predicate=='restricted' for a in atoms(c.node)) for g in groups for c in g):return group,info
    if len(group)>4 or any(c.occurrence or c.scope_open or not c.lexical or c.deferred or c.bindings or unresolved(c.node) or free_vars(c.node) for c in group):return group,info
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    if not 3<=len(ts)<=64 or low[0]!='the' or text.rstrip().endswith(('?','!')):return group,info
    subjects=set()
    for c in group:
        if not isinstance(c.node,Atom):return group,info
        roles=dict(c.node.roles);head=roles.get('subject');spec=world.seed['frames'].get(c.node.predicate,{})
        if not isinstance(head,Ref) or head.sort!='kind' or not (c.node.predicate=='state' or spec.get('stative')):return group,info
        # Bind the complete clause-initial nominal, not a coincidental first word.
        from .language import BE,HAVE
        cuts=[k for k in range(2,min(6,len(low))) if low[k] in BE|HAVE|set(world.forms)]
        if len(cuts)!=1:return group,info
        try:
            if Grounder(world).kind(ts[:cuts[0]],allow_label=True)!=head.name:return group,info
        except (Gap,WorkLimit,ValueError,TypeError,KeyError):return group,info
        subjects.add(head)
    if len(subjects)!=1:return group,info
    head=next(iter(subjects))
    # Another direct discourse mention is a competing referent; never pick a
    # nested owner merely because the lexical label happens to match.
    if any(head in mention_refs(c) for g in groups for c in g):return group,info
    prefix=solve(world,groups,limit=limit);info['checks']=prefix['attempted']
    paths=pragmatic_paths(prefix,len(groups),limit=8)
    shared=scoped_description_frontier(world,paths,len(groups),limit=128)
    matches=[]
    from .model import decode
    for row in shared:
        address=description_address(world,decode(row['meaning']))
        if address and address[0][2]==head:matches.append((row,address[0]))
    if len(matches)!=1:return group,{**info,'status':'scope_owner_open'}
    row,address=matches[0];pred,roles,_=address;parent=row['unit']
    sigs=tuple(path_signature(p['choices']) for p,_ in paths if not p.get('unresolved_sense_indices') and all(c.lexical and not c.scope_open and not c.occurrence for c in p['choices']) and (a:=description_address(world,p['choices'][parent].node)) and a[0]==address)
    if not sigs:return group,info
    out=[]
    for c in group:
        node=atom(pred,**dict(roles),content=atom('restricted',subject=head,content=c.node))
        if not constraints(world,node):return group,info
        out.append(replace(c,node=node,deferred=((ts[0].start,ts[-1].end),),sense='native_scoped_continuation',anchors=tuple(v for k,v in roles if k=='subject' and isinstance(v,Ref)),context_paths=sigs,description_parent=parent))
    # The referent is only a likely scoped identity, not an independent fact.
    # Preserve attachment uncertainty instead of silently selecting this sense.
    hole=open_attachment(head,ts,'scoped_continuation_attachment_open')
    out.append(Choice(hole,False,max(c.score for c in group)-3.,False,text,tuple((t.start,t.end) for t in ts),((ts[0].start,ts[-1].end),),True,'open_scoped_continuation'))
    return tuple(out),{**info,'status':'scoped_continuation','parent':parent,'head':encode(head),'alternatives':len(out),'support_verified':False}


def path_description_roots(world,path):
    """View earlier roots enriched by explicitly dependent source clauses."""
    roots=[c.node for c in path['choices']];sources=[{i} for i in range(len(roots))]
    consumed=set()
    for i,c in enumerate(path['choices']):
        j=c.description_parent
        if j is None or not 0<=j<i:continue
        merged=enrich_description(world,roots[j],c.node)
        if merged is not None:roots[j]=merged;sources[j].add(i);consumed.add(i)
    return [(i,n,sorted(sources[i])) for i,n in enumerate(roots) if i not in consumed]


def scoped_description_frontier(world,paths,count,*,limit=128):
    """Question-independent weighted common description, outside proof views.

    Open paths keep their probability mass. Only positive descriptive paths
    can contribute, and only distinct competing native trees are projected.
    The original alternatives remain in the graph; no projected term is
    admitted into either consensus world or treated as an independent source.
    """
    if world.chronological or not paths:return []
    eligible=[(p,w) for p,w in paths if not p.get('unresolved_sense_indices') and all(c.lexical and not c.scope_open and not c.occurrence for c in p['choices'])]
    mass=sum(w for _,w in eligible)
    if len(eligible)<2 or mass<.65 or mass-(1.-mass)<.20:return []
    out=[]
    projections=[dict((i,(n,units)) for i,n,units in path_description_roots(world,p)) for p,_ in eligible]
    for i in range(count):
        if any(i not in projection for projection in projections):continue
        choices=list(dict.fromkeys(p['choices'][i] for p,_ in eligible))
        if len(choices)<2 or len({semantic_key(c.node) for c in choices})<2:continue
        # Retain the full scope and avoid publishing a common whole of an
        # arbitrary nonveridical root. Positive AND is a safe address.
        if any(not isinstance(c.node,Atom) and not (isinstance(c.node,Form) and c.node.op=='and') for c in choices):continue
        common=shared_native_term(world,[p[i][0] for p in projections],limit=limit)
        if not isinstance(common,(Atom,Form)):continue
        if not any(a.predicate=='restricted' for a in atoms(common)):continue
        row={'unit':i,'meaning':encode(common),'weight':mass,'unknown_weight':max(0.,1.-mass),
             'source':choices[0].source,'alternatives':len(choices),'support_verified':False,'committed':False}
        if any(len(p[i][1])>1 for p in projections):
            row['source_units']=sorted(set().union(*(set(p[i][1]) for p in projections)))
            # Same scoped participants support a possible operation sense, but
            # co-reference is not proof of lexical equivalence. The original
            # fragment, including any locative dependency, remains intact.
            address=description_address(world,common);links=[]
            if address:
                from .concept_frontier import positive
                body=list(positive(address[1]))
                for hole in body:
                    if not isinstance(hole,Atom) or hole.predicate!='unresolved_fragment':continue
                    hr=dict(hole.roles)
                    if hr.get('reason')!='operation_sense_open' or 'object' not in hr:continue
                    for j in row['source_units']:
                        if j==i:continue
                        supplied=[description_address(world,p['choices'][j].node) for p,_ in eligible]
                        if any(not a or a[0]!=address[0] for a in supplied):continue
                        evidence=shared_native_term(world,[a[1] for a in supplied],limit=limit)
                        for candidate in positive(evidence):
                            if not isinstance(candidate,Atom) or candidate not in body:continue
                            cr=dict(candidate.roles);spec=world.seed['frames'].get(candidate.predicate,{})
                            if not spec.get('stative') or any(cr.get(k)!=hr.get(k) for k in ('subject','object')):continue
                            links.append({'source_unit':i,'evidence_unit':j,'fragment':encode(hole),'candidate':encode(candidate),'status':'role_compatible_support','lexically_resolved':False})
            row['open_dependency_support']=links
        out.append(row)
    return out


def interpreted_answer(world,path,query):
    """Exact native readout of a positive, source-owned but unproved root.

    Use the same term algebra and scoped projection as the native reader.
    A missing role grounding is not an invalid interpretation. Do not infer
    new facts, flatten restriction bodies, assume negation or return a proof.
    """
    from .concept_frontier import positive
    from .relational import description_report
    from .language import unresolved
    from .reasoning import free_vars,match
    if not isinstance(query,Atom) or unresolved(query):return None
    variables=free_vars(query)
    if variables:
        # A WH role can expose an incomplete source-owned native operand.
        # This is a structural interpretation, never a proof or projection
        # of the operand's scoped restriction into a global assertion.
        spec=world.seed['frames'].get(query.predicate,{})
        qr=dict(query.roles)
        if (len(variables)!=1 or not spec.get('stative') or not spec.get('describe_nested')
                or qr.get('content') not in variables or not isinstance(qr.get('subject'),Ref)):
            return None
        hits=[]
        for i,enriched,source_units in path_description_roots(world,path):
            c=path['choices'][i]
            if c.occurrence or not c.lexical or c.scope_open:continue
            for root in positive(enriched):
                if not isinstance(root,Atom) or free_vars(root) or not constraints(world,root):continue
                found=match(query,root)
                if not found:continue
                state,_,gaps=description_report(world,root)
                if state is False or state is True and not c.deferred:continue
                hits.append((found,{'unit':i,'source_units':source_units,'meaning':encode(root),'grounding_gaps':gaps,'source':c.source,'selected':c.selected,'deferred':c.deferred}))
        rows={tuple(sorted((v.name,semantic_key(x)) for v,x in b.items())):b for b,_ in hits}
        # Multiple incompatible bindings within one path remain open.
        if len(rows)!=1:return None
        # Explicit negative evidence is not a positive role description.
        b=next(iter(rows.values()))
        from .reasoning import substitute
        negative=semantic_key(Form('not',(substitute(query,b),)))
        if any(semantic_key(n)==negative for c in path['choices'] for n in positive(c.node)):return None
        return {'status':'supported','bindings':[{v.name:encode(x) for v,x in b.items()}],
                'proof_verified':False,'source_units':sorted({i for _,r in hits for i in r['source_units']}),
                'evidence':[r for _,r in hits]}
    key=semantic_key(query);opposite=semantic_key(Form('not',(query,)))
    support=[];denial=[]
    for i,c in enumerate(path['choices']):
        if c.occurrence or not c.lexical or c.scope_open:continue
        for root in positive(c.node):
            k=semantic_key(root)
            if k not in {key,opposite}:continue
            if unresolved(root) or free_vars(root) or not constraints(world,root):continue
            status,_,gaps=description_report(world,root)
            # Only a typed relational grounding gap qualifies; a parser
            # hypothesis alone does not override an unrelated native failure.
            if status is not None or not gaps:continue
            row={'unit':i,'meaning':encode(root),'grounding_gaps':gaps,'source':c.source,'selected':c.selected,'deferred':c.deferred}
            (support if k==key else denial).append(row)
    if bool(support)==bool(denial):return None
    evidence=support or denial
    return {'status':'supported' if support else 'denied','bindings':[],'proof_verified':False,'source_units':sorted({r['unit'] for r in evidence}),'evidence':evidence}


def query_concepts(world, units, source_rows=()):
    """Read-only concept addresses from source consensus, not lexical lessons.

    An explicit genitive proper name can be referred to by its exact proper
    head in a question (Earth's Moon -> the Moon). No lower-case generic
    category or global alias is created. Ambiguous addresses stay ambiguous.
    """
    from .model import decode
    import re
    from .concept_frontier import positive
    found={};addressed=set()
    def addressed_mentions(node):
        if isinstance(node,Form) and node.op in {'and','contrast','past'}:
            for child in node.args:yield from addressed_mentions(child)
            return
        content=_qualified_source_content(node)
        if content is not None:
            yield from addressed_mentions(content);return
        if isinstance(node,Atom) and not node.predicate.startswith('unresolved_fragment'):
            for _,ref in node.roles:
                if isinstance(ref,Ref) and ref.sort=='kind':yield ref
    # A query needs an address, not a completed assertion. Exact native
    # concept handles remain referenceable inside unresolved/scoped source
    # roots too; the ordinary proof layer still decides what can be said
    # about them and cannot flatten their original scope.
    for src in source_rows:
        for alternative in src.get('alternatives',()):
            if alternative.get('provider')!='native_graph':continue
            if not alternative.get('scope_open') and not alternative.get('occurrence'):
                addressed.update(addressed_mentions(decode(alternative['content'])))
            for term in atoms(decode(alternative['content'])):
                for _,ref in term.roles:
                    if isinstance(ref,Ref) and ref.sort=='kind':found.setdefault(ref.name,set()).add(ref)
    for row in units:
        if row.get('status') not in {'partial_agreement','closed_agreement'}:continue
        for value in row.get('common',()):
            node=decode(value)
            def matrix_roots(n):
                for a in positive(n):
                    if isinstance(a,Form) and a.op in {'purpose','because','means','past'}:
                        yield from matrix_roots(a.args[0])
                    else:yield a
            for r in (v for a in matrix_roots(node) if isinstance(a,Atom) for _,v in a.roles if isinstance(v,Ref) and v.sort=='kind'):
                found.setdefault(r.name,set()).add(r)
                if "'s " in r.name and row['unit']<len(source_rows):
                    # Check exact source casing; don't equate any generic X
                    # with somebody's X. The alias is query-session only.
                    head=r.name.split("'s ",1)[1]
                    for m in re.finditer(r"[’']s\s+([A-Z][\w-]*(?:\s+[A-Z][\w-]*)*)",source_rows[row['unit']]['text']):
                        if m.group(1).casefold()==head:found.setdefault('@proper:'+m.group(1),set()).add(r)
    # An opaque nested handle is a reference candidate, not a new address
    # that supersedes an explicitly owned proper head. Keep it inspectable
    # without letting newly retained partial prose shadow an earlier address
    # (e.g. Moon inside an open genitive versus the owned Earth's Moon).
    for name,refs in tuple(found.items()):
        if not name.startswith('@proper:'):continue
        label=name.split(':',1)[1].casefold();exact=found.get(label,set())
        if exact and not exact&addressed:
            found.setdefault('@unresolved:'+label,set()).update(exact)
            del found[label]
    # A definite descriptive mention may be addressed by a shorter exact
    # suffix of its own source span. This is an episode-local reference,
    # not subtype or synonym acquisition. Do not displace an exact address;
    # competing descriptions keep the address ambiguous.
    aliases={}
    for row in units:
        if row.get('status') not in {'partial_agreement','closed_agreement'} or row['unit']>=len(source_rows):continue
        src=source_rows[row['unit']]
        active=src.get('source_activation',{}).get('nominal_constraints',())
        present={semantic_key(decode(n)) for n in row.get('common',())}
        for a in active:
            root=decode(a['meaning'])
            if not all(semantic_key(n) in present for n in positive(root)):continue
            for name in a['aliases']:aliases.setdefault(name,set()).add(decode(a['owner']))
    for name,refs in aliases.items():found.setdefault(name,set()).update(refs)
    collective_addresses={}
    for src in source_rows:
        c=src.get('source_activation',{}).get('situated_identity',{}).get('collective')
        if not c:continue
        ref=decode(c['reference']);kind=decode(c['kind']);label=kind.name.split()[-1]
        collective_addresses[(src['index'],tuple(c['span']))]=(ref,kind)
        # Retain the exact plural surface as a source-relative address;
        # normalization to a known singular kind must not erase plurality.
        a,b=c['span'];surface=src['text'][a:b].casefold();head=surface.split()[-1]
        for name in {surface,head}:
            found.setdefault('@definite:'+name,set()).add(ref)
            found.setdefault('@collective:'+name,set()).add(ref)
        for name in {kind.name,label,surface,head}:
            found.setdefault('@counted:'+name,set()).add(ref)
        found.setdefault('@member:'+ref.name,set()).add(kind)
    # A counted contextual controller can be addressed by its definite head,
    # but not by an indefinite singular or a general kind query. This mapping
    # exists solely for the source-relative question, not the knowledge store.
    counted={}
    for src in source_rows:
        for m in src.get('source_activation',{}).get('mentions',()):
            if m.get('count_hypothesis',0)<=1:continue
            ref=decode(m['reference']);label=ref.name.split()[-1]
            address=(src['index'],tuple(m['span']))
            if address in collective_addresses:ref=collective_addresses[address][0]
            counted.setdefault(label,[]).append((*address,ref))
    for src in source_rows:
        joint=src.get('source_activation',{}).get('joint',{})
        for a in joint.get('alternatives',()):
            ref=decode(a['controller']);label=next((kind.name.split()[-1] for r,kind in collective_addresses.values() if r==ref),ref.name.split()[-1])
            owners=[x for x in a['reference_sources'] if x.get('count_hypothesis',0)>1]
            if len(counted.get(label,()))!=1 or len(owners)!=1:continue
            address=counted[label][0]
            if address==(owners[0]['unit'],tuple(owners[0]['span']),ref) and ref.sort=='kind':
                found.setdefault('@definite:'+label,set()).add(ref)
    return {name:tuple(sorted(refs,key=repr)) for name,refs in found.items()}


def local_interpretation(world, query, consensus, source_rows):
    """Expose an independently retained native meaning across unrelated holes.

    No proof promotion, no score based on the question, no inferred events.
    The input is the pre-question source consensus. Only a plain native
    proposition or an unqualified WH situation projection may be matched.
    Use the existing native structural matcher, with conceptual rather than
    actual-instance answer slots. Negative and modal scopes stay intact.
    """
    from .model import Var,decode
    from .reasoning import free_vars,match,substitute,semantic_key
    from .grounding import constraints
    from .language import unresolved
    from .concept_frontier import positive
    if unresolved(query):return None
    historical=isinstance(query,Form) and query.op=='past' and isinstance(query.args[0],Atom)
    if isinstance(query,Form) and not historical:return local_link_interpretation(world,query,consensus,source_rows)
    if not isinstance(query,Atom) and not historical:return None
    if not historical and query.predicate=='situation':
        qr=dict(query.roles)
        if set(qr)!={'content','id','mode'} or not isinstance(qr['id'],Var) or not isinstance(qr['mode'],Var) or not isinstance(qr['content'],Atom):return None
        query=qr['content']
    roles=dict(query.args[0].roles if historical else query.roles);variables=free_vars(query)
    if variables:
        # A descriptive role may refer to an opaque concept rather than a
        # concrete scene instance. Widen only the answer's representation;
        # the role contract and exact remaining arguments stay fixed.
        if len(variables)!=1 or next(iter(variables)).name!='answer':return None
        v=next(iter(variables));base=query.args[0] if historical else query;spec=world.seed['frames'].get(base.predicate,{})
        if not spec or v not in roles.values() or v.sort not in {'entity','any','kind'}:return None
        query=atom(base.predicate,**{k:Var(v.name,'any') if value==v else value for k,value in roles.items()})
        if historical:query=Form('past',(query,))
    if not constraints(world,query):return None
    hits={};negative=False
    for row in consensus['units']:
        if row.get('status') not in {'partial_agreement','closed_agreement'}:continue
        for raw in row.get('common',()):
            for root in positive(decode(raw)):
                if isinstance(root,Form) and root.op=='not':
                    if match(query,root.args[0]) is not None:negative=True
                    continue
                if historical and isinstance(root,Form) and root.op=='past' and isinstance(root.args[0],Form) and root.args[0].op=='not':
                    if match(query,Form('past',(root.args[0].args[0],))) is not None:negative=True
                    continue
                if not (isinstance(root,Atom) or historical and isinstance(root,Form) and root.op=='past') or unresolved(root) or not constraints(world,root):continue
                b=match(query,root)
                if b is None:continue
                # Explicit opposing evidence cannot be hidden by the hole.
                key=tuple(sorted((v.name,semantic_key(x)) for v,x in b.items()))
                hits.setdefault(key,{'bindings':[{v.name:encode(x) for v,x in b.items()}] if b else [],'sources':[]})['sources'].append({'unit':row['unit'],'meaning':encode(root),'source':source_rows[row['unit']]['text']})
    if negative or len(hits)!=1:return None
    value=next(iter(hits.values()))
    return {'status':'probable','answer_status':'supported','evidence_level':'interpreted_hypothesis','reason':'independent_source_meaning','support_verified':False,'committed':False,'bindings':value['bindings'],'source_units':sorted({x['unit'] for x in value['sources']}),'source_interpretations':value['sources'],'query_meaning':encode(query)}


def local_link_interpretation(world,query,consensus,source_rows):
    """Read a native situation join from the owned source tree, not its effect.

    A missing type is not a reason to discard a source-described purpose.
    Do not extract a link through negation, possibility or attribution, or
    pretend that an intention has occurred. Use the native situation planner.
    """
    from .model import decode
    from .reasoning import free_vars,match
    from .concept_frontier import positive
    from .situations import plan,selection
    from .language import unresolved
    from .relational import description_report
    if world.chronological or query.op!='and' or len(query.args)!=3:return None
    root,link,answer=query.args
    if not all(isinstance(x,Atom) for x in query.args):return None
    if (root.predicate,link.predicate,answer.predicate)!=('situation','situation_link','situation'):return None
    r,l,a=map(lambda x:dict(x.roles),query.args)
    matrix=r.get('content');facet=l.get('facet')
    if not isinstance(matrix,Atom) or free_vars(matrix) or facet not in {'why','how'}:return None
    if query!=selection(matrix,facet):return None
    if not constraints(world,matrix):return None
    hits={};negative=False
    for row in consensus['units']:
        if row.get('status') not in {'partial_agreement','closed_agreement'}:continue
        for raw in row.get('common',()):
            for n in positive(decode(raw)):
                if isinstance(n,Form) and n.op=='not' and match(matrix,n.args[0]) is not None:negative=True
                if not isinstance(n,Form) or n.op not in {'purpose','because','means'} or unresolved(n) or not constraints(world,n):continue
                if description_report(world,n)[0] is False:continue
                leaves,edges,attrs,focus,groups=plan(n)
                for src,dst,kind in edges:
                    if dst!=focus or not isinstance(src,int) or not isinstance(dst,int):continue
                    if kind not in ({'purpose','cause'} if facet=='why' else {'method'}):continue
                    target,occurred,_=leaves[dst];goal,goal_occurred,_=leaves[src]
                    if occurred or goal_occurred or match(matrix,target) is None:continue
                    if any(i in (src,dst) for i,_,_ in attrs):continue
                    # Keep native intended wrapper; its content is not a fact.
                    key=(kind,semantic_key(goal))
                    hits.setdefault(key,{'goal':goal,'relation':kind,'sources':[]})['sources'].append({'unit':row['unit'],'meaning':encode(n),'source':source_rows[row['unit']]['text']})
    if negative or len(hits)!=1:return None
    hit=next(iter(hits.values()))
    return {'status':'probable','answer_status':'supported','evidence_level':'interpreted_hypothesis','reason':'independent_source_situation_link','support_verified':False,'committed':False,'bindings':[{'answer':encode(hit['goal']),'relation':hit['relation']}],'source_units':sorted({s['unit'] for s in hit['sources']}),'source_interpretations':hit['sources'],'query_meaning':encode(query)}


def owned_matrix_fragment(world,text,group,activation):
    """Admit an agreed native matrix with an independently local attachment.

    All retained role alternatives must agree. A spatial nominal suffix is
    not evidence for a new assertion: keep it deferred at its source address.
    No modal, attribution, relative clause, or unsearched domain is admitted.
    """
    if group:return group
    from .model import decode
    from .language import Grounder,explicit_past_surface
    f=activation.get('role_frontier',{});terms=f.get('terms',())
    if f.get('exhausted') or not terms or any(t['open_roles'] or t['scope_tokens'] for t in terms):return group
    if len({(tuple(t['anchor']),semantic_key(decode(t['meaning']))) for t in terms})!=1:return group
    t=terms[0];ts=Grounder(world).tokens(text);low=[str(w).casefold() for w in ts]
    selected=set(map(tuple,t['selected']));deferred=set(map(tuple,t['deferred']))
    prefix=next((i for i,w in enumerate(ts) if (w.start,w.end) not in selected),len(ts))
    if prefix==len(ts) or prefix==0 or any((w.start,w.end) not in deferred for w in ts[prefix:]):return group
    if any(tuple(v['selected'])!=tuple(t['selected']) for v in terms):return group
    markers=set(world.seed['spatial_relation_surfaces'])|set(world.seed['topology_surfaces'])|set(world.seed.get('open_locative_attachments',()))
    for marker in sorted(markers,key=lambda m:-len(m.split())):
        m=marker.split();end=prefix+len(m)
        if low[prefix:end]!=m:continue
        if end<len(ts) and low[end] in {'a','an','the'}:end+=1
        if end+1!=len(ts):continue
        # Require a delimited, physically compatible nominal; an opaque head
        # may stay unresolved. Do not infer its type.
        refs=[decode(r['reference']) for r in activation.get('mentions',()) if tuple(r['span'])==(ts[end].start,ts[end].end) and 'delimited_nominal' in r['reasons']]
        if not refs or not all(world.compatibility(r,'physical') is not False for r in refs):continue
        n=decode(t['meaning'])
        if not constraints(world,n):return group
        # The profile currently admits only uninflected/present matrix terms;
        # explicit past must be represented before any projection.
        anchor=next(w for w in ts if (w.start,w.end)==tuple(t['anchor']))
        if explicit_past_surface(world,str(anchor).casefold()):n=Form('past',(n,))
        return (Choice(n,False,4.,True,text,tuple(t['selected']),tuple(t['deferred']),False,'owned_matrix_fragment'),)
    return group



def _local_spatial_suffix(world,ts,low,activation,start,stop):
    """A delimited spatial nominal may be retained without choosing its owner.

    Only the existing native spatial surfaces and a source-addressed nominal
    spanning the *whole* suffix license this. No stripping arbitrary words.
    """
    from .model import decode
    from .language import ARTICLE
    spatial=set(world.seed['spatial_relation_surfaces'])|set(world.seed['topology_surfaces'])|set(world.seed.get('open_locative_attachments',()))
    for spec in world.seed['frames'].values():
        for markers,role in zip(spec['pattern'],spec['pattern'][1:]):
            if isinstance(markers,list) and isinstance(role,str) and spec['roles'].get(role)=='place':
                spatial.update(m for m in markers if m in {'in','at','on','inside','within'})
    for marker in sorted(spatial,key=lambda m:-len(m.split())):
        parts=marker.split();end=start+len(parts)
        if low[start:end]!=parts:continue
        if end<stop and low[end] in ARTICLE:end+=1
        if end>=stop:continue
        matches=[m for m in activation['mentions']
                 if tuple(m['span'])==(ts[end].start,ts[stop-1].end) and 'delimited_nominal' in m['reasons']]
        if len(matches)==1 and world.compatibility(decode(matches[0]['reference']),'physical') is not False:
            m=matches[0]
            return {'reference':m['reference'],'span':m['span'],'basis':m['reasons'],'marker':marker}
    return None


def _source_address(world,unit,span):
    return f'{getattr(world,"reading_source_id","continuous")}:{unit}:{span[0]}:{span[1]}'


def _named_collective_members(world,text,unit,ts,low,start,group,kind,amount,past):
    """Bind an explicit exhaustive enumeration to its own collective.

    Names are independent native addresses, not kinds or inferred witnesses.
    The list must be positive, exact, complete and noncolliding. Reuse the
    native part-whole relation; membership never licenses distribution of
    the group's other predicates to the named individuals.
    """
    import re
    if low[start:start+3]!=['their','names','were' if past else 'are']:return None
    a=start+3
    if a<len(ts) and low[a] in {'—',':'}:a+=1
    # Explicit coordination, including Oxford comma. No ignored suffix.
    names=[];i=a
    while i<len(ts):
        w=str(ts[i]);label=w.casefold()
        if not (w[0].isupper() and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',w)) or label in world.seed['kinds'] or label in world.forms or label in world.seed['modal_forms']:return None
        if any(e.label==label for e in world.entities.values()) or any(str(ts[j]).casefold()==label for j in names):return None
        names.append(i);i+=1
        if i==len(ts):break
        if low[i]==',':
            i+=1
            if i<len(ts) and low[i]=='and':
                i+=1
                if i!=len(ts)-1:return None
            elif i>=len(ts)-1:return None
        elif low[i]=='and':
            i+=1
            if i!=len(ts)-1:return None
        else:return None
    if len(names)!=amount or not names or 'and' not in low[a:]:return None
    trial=world.fork();nodes=[];members=[]
    try:
        for j in names:
            span=(ts[j].start,ts[j].end);label=str(ts[j]);trial.step+=1
            trial.input_id=f'hypothetical:situation:{unit}:{span[0]}';trial.interpretation_refs.clear();trial.holes.clear()
            ref=trial.introduce(label,kind.name,text=text,named=True,address=_source_address(world,unit,span))
            facts=(atom('part_of',subject=ref,object=group),atom('designation',subject=ref,label=label))
            nodes.extend(Form('past',(n,)) if past else n for n in facts)
            members.append({'unit':unit,'span':span,'kind':encode(kind),'reference':encode(ref),'collective':encode(group),'label':label,'past':past})
        if not all(constraints(trial,n) for n in nodes):return None
    except (Gap,ValueError,TypeError,KeyError,WorkLimit):return None
    world.__dict__.update(trial.__dict__)
    return nodes,members


def _continue_collective_names(world,text,unit,ts,low,source_rows):
    """An explicit immediately following enumeration enriches a prior group.

    Do not resolve a plural pronoun by inventing or choosing a collective
    among competing earlier introductions. Keep historical scope intact.
    """
    from .model import decode
    if not source_rows or low[:2]!=['their','names']:return (),None
    introductions=[r['source_activation']['situated_identity']['collective'] for r in source_rows if r.get('source_activation',{}).get('situated_identity',{}).get('collective')]
    if len(introductions)!=1:return (),None
    c=introductions[0]
    if c['unit']!=unit-1 or source_rows[-1]['source_activation']['situated_identity'].get('members'):return (),None
    ref=decode(c['reference']);kind=decode(c['kind'])
    if ref not in world.entities:return (),None
    result=_named_collective_members(world,text,unit,ts,low,0,ref,kind,c['count'],c['past'])
    if result is None:return (),None
    nodes,members=result
    receipt={'status':'precomposition_members','introduced':members,'resumed':[],'role_addresses':[], 'members':members,'partial_network':True,'scope_open':False,'collective_source_unit':c['unit']}
    return (Choice(Form('and',tuple(nodes)),False,4.,True,text,tuple((t.start,t.end) for t in ts),(),False,'source_situation'),),receipt


def _counted_source_situation(world,text,unit,ts,low,activation):
    """An explicitly counted existential introduces one collective address.

    Do not create N individual witnesses, or classify the collective itself
    as a member. The ordinary native count relation owns the member kind.
    An attached coordinated clause remains open, not part of the count.
    """
    from .model import decode
    from .language import Grounder,BE,ARTICLE
    from .meaning_search import TEMPORAL_ADJUNCTS
    g=Grounder(world)
    starts=[i for i in range(len(ts)-3) if low[i]=='there' and low[i+1] in BE and g.number(low[i+2]) is not None]
    if len(starts)!=1:return (),None
    i=starts[0];amount=g.number(low[i+2]);a=i+3
    if amount is None or amount<2 or low[i+1] not in {'are','were'}:return (),None
    reports={w for sp in world.seed.get('clause_frames',{}).values() for w in sp['forms']}
    if set(low)&(SCOPE|set(world.seed['modal_forms'])|reports|set(world.seed['non_head_modifiers'])|{'or','but','which','who','that','as','according','suppose','imagine','perhaps','maybe','probably','fiction','story','dream','\"','“','”',"'",'‘','’'}):return (),None
    # A leading independently recognizable temporal preface may remain
    # unresolved. Arbitrary preceding material may not be dropped.
    if i and not (low[0] in TEMPORAL_ADJUNCTS and low[i-1]=='time' and not any(w in world.forms or w in BE for w in low[:i])):return (),None
    stop=next((j for j in range(a,len(ts)) if low[j] in {',','and',';','—'}),len(ts))
    if stop<=a or stop<len(ts) and low[stop:stop+2]!=[',','and']:return (),None
    if not (g.singular(low[stop-1])!=low[stop-1] or low[stop-1] in world.seed['plurals']):return (),None
    span=(ts[a].start,ts[stop-1].end)
    candidates=[m for m in activation.get('mentions',()) if tuple(m['span'])==span and m.get('count_hypothesis')==amount]
    if len(candidates)!=1:return (),None
    kind=decode(candidates[0]['reference'])
    if kind.sort!='kind' or kind.name in world.seed.get('mass_nouns',()):return (),None
    trial=world.fork();trial.step+=1;trial.input_id=f'hypothetical:situation:{unit}:{span[0]}';trial.interpretation_refs.clear();trial.holes.clear()
    try:ref=trial.introduce('@collective:'+kind.name,'entity',text=text,address=_source_address(world,unit,span))
    except Gap:return (),None
    count=atom('count',subject=ref,object=kind,count=Number(amount))
    past=low[i+1]=='were';root=Form('past',(count,)) if past else count
    # Resolve only a complete, explicitly enumerated naming clause. A
    # mismatched, ambiguous, or partial list remains an open attachment.
    parts=[root];members=[];end=stop
    if stop<len(ts):
        result=_named_collective_members(trial,text,unit,ts,low,stop+2,ref,kind,amount,past)
        if result is not None:
            nodes,members=result;parts.extend(nodes);end=len(ts)
    selected=tuple((t.start,t.end) for t in ts[i:end]);deferred=tuple((t.start,t.end) for t in (*ts[:i],*ts[end:]))
    for remainder in (ts[:i],ts[end:]):
        if remainder:
            x,y=remainder[0].start,remainder[-1].end
            parts.append(atom('unresolved_fragment',subject=ref,surface=text[x:y],start=Number(x),end=Number(y),reason='collective_context_open'))
    node=parts[0] if len(parts)==1 else Form('and',tuple(parts))
    row={'unit':unit,'span':span,'kind':encode(kind),'reference':encode(ref),'count':amount,'past':past}
    receipt={'status':'precomposition_collective','introduced':[row,*members],'resumed':[],'role_addresses':[], 'collective':row,'members':members,'partial_network':bool(deferred or members),'scope_open':False}
    if not constraints(trial,node):return (),None
    world.__dict__.update(trial.__dict__)
    return (Choice(node,False,4.,True,text,selected,deferred,False,'source_situation'),),receipt


def _scoped_source_situation(world,text,unit,ts,low,source_rows=()):
    """Reuse the native scope composer on exact existing situation identities.

    Never flatten a reported proposition, modality or request. In particular
    a quote may address a participant without licensing the quoted action.
    Only explicit matrix names may establish source-local identities;
    no witness allocation inside quoted content or native event is admitted.
    """
    from .language import Grounder,unresolved,PRONOUN
    from .reasoning import free_vars
    from .reading import speech_layout
    layout=speech_layout(world,ts,text)
    matrix=layout[0] if layout is not None else None
    if not low or (matrix[0].lower() if matrix else low[0]) in PRONOUN|{'a','an'}:return (),None
    forms={f for spec in world.seed.get('clause_frames',{}).values() for f in spec['forms']}
    modal=set(world.seed['modal_forms']);phrases=[p.split() for p in world.seed.get('modal_phrases',{})]
    phrases+= [p[:1]+['not']+p[1:] for p in phrases]
    # A locally named or uniquely definite matrix participant is necessary;
    # do not choose an antecedent based on its attention score.
    candidates=[]
    prepared=world.fork() if layout is not None else world
    if layout is not None:prepared.diagnostics=False
    introduced=[];speech_names=[];untyped=[]
    if layout is not None:
        # An independently owned name in the speech matrix can introduce an
        # opaque referent. Its required role is not a learned category.
        import re
        for role,tokens in (('subject',matrix),('recipient',layout[2])):
            if not tokens:continue
            span=(tokens[0].start,tokens[-1].end)
            try:ref=Grounder(prepared).np(tokens,text,expected='person',allow_new=False,subject=role=='subject')
            except Gap as exc:
                reserved=SCOPE|JOIN|MARKERS|set(world.forms)|forms|modal|set(world.seed['kinds'])|PRONOUN|{'if','unless','maybe','perhaps','probably','then','not','no','the','a','an'}
                if not str(exc).startswith('missing_reference:') or any(str(w).casefold() in reserved or not (str(w)[0].isupper() and re.fullmatch(r'[^\W\d_]+(?:-[^\W\d_]+)*',str(w))) for w in tokens):return (),None
                prepared.step+=1;prepared.input_id=f'hypothetical:situation:{unit}:{span[0]}'
                prepared.interpretation_refs.clear();prepared.holes.clear()
                try:ref=prepared.introduce(' '.join(map(str,tokens)),'entity',text=text,named=True,address=_source_address(world,unit,span))
                except Gap:return (),None
                introduced.append({'unit':unit,'span':span,'reference':encode(ref),'kind':encode(Ref('entity','kind')),'role':role})
            if ref not in prepared.entities or prepared.compatibility(ref,'person') is False:return (),None
            if prepared.compatibility(ref,'person') is not True or prepared.entities[ref].provisional:
                if ref not in world.entities and not prepared.entities[ref].display:return (),None
                speech_names.append(ref);untyped.append(span)
    spans=[matrix] if matrix is not None else [ts[:i] for i in range(1,min(5,len(ts))) if low[i] in forms|modal or any(low[i:i+len(p)]==p for p in phrases)]
    for tokens in spans:
        trial=prepared.fork();trial.diagnostics=False
        try:owner=Grounder(trial).np(tokens,text,allow_new=False,subject=True)
        except (Gap,ValueError,KeyError,TypeError,WorkLimit):continue
        if owner not in prepared.entities:continue
        candidates.append((owner,tokens[0].start,tokens[-1].end))
    if len(set(candidates))!=1:return (),None
    owner,a,b=candidates[0];trial=prepared.fork();trial.diagnostics=False
    trial.interpretation_refs.clear();trial.holes.clear()
    trial._source_speech_names=tuple(speech_names)
    try:
        node,occ=Grounder(trial).decode(text)
        root=node
        while isinstance(root,Form) and root.op in {'past','perfect'}:root=root.args[0]
        if isinstance(root,Atom) and root.predicate in {sp['frame'] for sp in world.seed['clause_frames'].values()}:
            if dict(root.roles).get('subject')!=owner:return (),None
            if occ:node=Form('past',(node,));occ=False
        elif isinstance(root,Form) and root.op in {'possible','capable','permitted','obligatory','necessary','future','not'} or isinstance(root,Atom) and root.predicate=='modal_unspecified':
            # Retain only scope whose participant is actually the matrix owner.
            if not any(dict(a.roles).get('subject')==owner for a in atoms(root)):return (),None
        else:return (),None
        if occ or free_vars(node) or set(trial.entities)!=set(prepared.entities) or trial.claims!=prepared.claims or trial.holes or not constraints(prepared,node):return (),None
        if any(r.sort=='entity' and r not in prepared.entities
               for a in atoms(node) for _,r in a.roles if isinstance(r,Ref)):return (),None
    except (Gap,ValueError,TypeError,KeyError,WorkLimit):return (),None
    from .situations import scoped_content_parts
    open_scope=unresolved(node) and not bool(scoped_content_parts(node))
    receipt={'status':'native_scoped_situation','introduced':introduced,'resumed':[],
        'role_addresses':[{'role':'subject','span':(a,b),'reference':encode(owner)}],
        'partial_network':True,'scope_open':open_scope,'native_scope':encode(node)}
    if isinstance(root,Atom) and 'recipient' in dict(root.roles):
        # Recipient is a matrix participant, not a projected quoted fact.
        receipt['recipient']=encode(dict(root.roles)['recipient'])
    if layout is not None:
        from .reading import utterance_chunks
        receipt['utterance_spans']=[[(w.start,w.end) for w in part] for part in utterance_chunks(layout[3])]
        if layout[2]:receipt['role_addresses'].append({'role':'recipient','span':(layout[2][0].start,layout[2][-1].end),'reference':receipt.get('recipient')})
    # Adjacent directed turns provide a possible reverse perspective, not
    # evidence that the current speaker actually addresses the previous one.
    # Keep the unaddressed interpretation; evaluate the hint in a fresh fork.
    extra=()
    if layout is not None and not layout[2] and isinstance(root,Atom) and root.predicate=='say' and 'recipient' not in dict(root.roles) and unresolved(node) and source_rows:
        from .model import decode
        prior=source_rows[-1].get('source_activation',{}).get('situated_identity',{})
        previous=decode(prior['native_scope']) if prior.get('native_scope') else None
        if isinstance(previous,Form) and previous.op=='past':previous=previous.args[0]
        if isinstance(previous,Atom) and previous.predicate=='say' and any(a['role']=='recipient' for a in prior.get('role_addresses',())):
            roles=dict(previous.roles);other=roles.get('subject')
            if roles.get('recipient')==owner and other!=owner and other in prepared.entities:
                hypothesis=prepared.fork();hypothesis.diagnostics=False;hypothesis.interpretation_refs.clear();hypothesis.holes.clear()
                hypothesis._source_speech_names=tuple(speech_names)
                hypothesis._source_speech_recipient=(owner,other)
                try:
                    n,completed=Grounder(hypothesis).decode(text)
                    if completed:n=Form('past',(n,))
                    nr=n.args[0] if isinstance(n,Form) and n.op=='past' else n
                    if isinstance(nr,Atom) and nr.predicate=='say' and dict(nr.roles).get('recipient')==other and not free_vars(n) and not unresolved(n) and constraints(prepared,n) and set(hypothesis.entities)==set(prepared.entities) and hypothesis.claims==prepared.claims:
                        receipt['perspective_hypotheses']=[{'recipient':encode(other),'meaning':encode(n),'source_unit':source_rows[-1]['index'],'basis':'reciprocal_directed_turn','asserted':False,'unknown_alternative':True}]
                        if open_scope:extra=(Choice(n,False,-3.,False,text,tuple((t.start,t.end) for t in ts),(),True,'perspective_hypothesis'),)
                except (Gap,ValueError,TypeError,KeyError,WorkLimit):pass
    if introduced:world.__dict__.update(prepared.__dict__)
    return (Choice(node,False,4.,True,text,tuple((t.start,t.end) for t in ts),tuple(untyped),open_scope,'source_situation'),*extra),receipt


def compose_source_situation(world,text,unit,activation,source_rows=()):
    """Compose from source-addressed native roles before serial clause search.

    Allocate only exact, independently owned concrete noun addresses in a
    transaction. Role spans, not equal kind handles, identify witnesses.
    Unknown adverb scope remains open; a spatial nominal suffix may remain
    deferred without asserting its attachment. No new events or learned facts.
    """
    from .model import decode
    from .language import Grounder,ARTICLE,explicit_past_surface,check_lexical_domains
    from .reasoning import free_vars
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    if not ts or text.rstrip().endswith(('?','!')):return (),None
    group,receipt=_counted_source_situation(world,text,unit,ts,low,activation)
    if receipt is not None:return group,receipt
    group,receipt=_continue_collective_names(world,text,unit,ts,low,source_rows)
    if receipt is not None:return group,receipt
    group,receipt=_scoped_source_situation(world,text,unit,ts,low,source_rows)
    if receipt is not None:return group,receipt
    f=activation.get('role_frontier',{});terms=f.get('terms',())
    if not terms or f.get('exhausted'):return (),None
    # One independent matrix operation. Do not flatten coordination,
    # modality, attribution, conditionals or embedded event islands.
    report={w for sp in world.seed.get('clause_frames',{}).values() for w in sp['forms']}
    unsafe=SCOPE|JOIN|PUNCT|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|report|{'which','who','that','as','but','according','suppose','imagine','perhaps','maybe','probably','fiction','story','dream','"','“','”',"'"}
    conjunction_commas=all(i+1<len(low) and low[i+1]=='and' for i,w in enumerate(low) if w==',')
    if set(low)&(unsafe-({'and',','} if conjunction_commas else {'and'})):return (),None
    anchors={tuple(x['span']) for x in activation.get('open_contracts',())}
    if len(anchors)>1 or 'and' in low:
        lanes=_coordinated_source_lanes(world,ts,low,activation,terms)
        return _bind_source_situation(world,text,unit,ts,low,lanes) if lanes else ((),None)
    if len(anchors)!=1 or 'and' in low:return (),None
    ix={t.start:i for i,t in enumerate(ts)};ends={t.end:i+1 for i,t in enumerate(ts)}
    allsp={(t.start,t.end) for t in ts}
    possibilities=[]
    for t in terms:
        if t['open_roles'] or t['scope_tokens']:continue
        n=decode(t['meaning']);bound=t['bound'];sub=bound.get('subject')
        if not isinstance(n,Atom) or free_vars(n) or sub is None:continue
        if n.predicate not in world.seed['frames'] or any(not isinstance(v,Ref) for _,v in n.roles):continue
        # Do not equate a compound description with a familiar suffix.
        # Require an explicitly delimited controller at the matrix start.
        a=ix[sub['span'][0]];b=ends[sub['span'][1]];j=ix[t['anchor'][0]]
        named=a==0 and b>a and 'named_identity' in sub['basis']
        if not named and (a!=1 or low[0] not in {'a','an','the'} or b<=a or not {'lexical_kind','delimited_nominal'}&set(sub['basis'])):continue
        if b!=j and not (b+1==j and sub.get('open_modifier')):continue
        if not all(c.get('fit') is not False and not c.get('inherited') and not c.get('reference_sources') for c in bound.values()):continue
        selected=set(map(tuple,t['selected']));missing=allsp-selected
        modifier={(ts[b].start,ts[b].end)} if sub.get('open_modifier') else set()
        rest=missing-modifier
        attachment=None
        if rest:
            # The only extra material currently licensed is an explicitly
            # delimited final spatial nominal. Its meaning/ownership is open.
            k=min(ix[x[0]] for x in rest)
            if rest!={(w.start,w.end) for w in ts[k:]}:continue
            if k<=j:continue
            attachment=_local_spatial_suffix(world,ts,low,activation,k,len(ts))
            if not attachment:continue
        possibilities.append((t,n,bool(modifier),attachment,tuple(sorted(rest))))
    if not possibilities:return (),None
    # Competing lexical frames or role addresses remain with the general
    # composer. A rejected opaque head is not silently certified as manner.
    keys={(semantic_key(n),tuple((r,tuple(c['span'])) for r,c in sorted(t['bound'].items()))) for t,n,_,_,_ in possibilities}
    if len(keys)!=1:return (),None
    t,n,open_scope,attachment,attachment_spans=possibilities[0]
    # Unless the only alternative is the opaque modifier-bearing controller,
    # require agreement of the full role frontier before introducing witnesses.
    for other in terms:
        if other is t:continue
        if semantic_key(decode(other['meaning']))==semantic_key(n):continue
        ob=other['bound'];sb=t['bound']
        if not (open_scope and other['frame']==t['frame'] and not other['open_roles'] and not other['scope_tokens']
                and set(ob)==set(sb) and all(ob[r]['reference']==sb[r]['reference'] and ob[r]['span']==sb[r]['span'] for r in sb if r!='subject')
                and ob['subject']['span'][0]==sb['subject']['span'][0] and ob['subject']['span'][1]==ts[ix[t['anchor'][0]]-1].end):return (),None
    if attachment:t={**t,'local_attachment':attachment_spans,'attachment_operand':attachment}
    return _bind_source_situation(world,text,unit,ts,low,[(t,n)],open_scope)


def _bind_source_situation(world,text,unit,ts,low,lanes,open_scope=False):
    """Materialize a joint native source-role domain, not a kind substitution.

    A mention address has one witness throughout the conjunction. Explicit
    introductions allocate before constructing any relation; definite roles
    can resume only an existing compatible address. A bounded ambiguous
    definite domain yields competing native trees, not a merged entity.
    """
    from itertools import product
    from .model import decode
    from .language import explicit_past_surface,check_lexical_domains,lexical_frame
    trial=world.fork();ix={t.start:i for i,t in enumerate(ts)};ends={t.end:i+1 for i,t in enumerate(ts)}
    receipt={'introduced':[],'resumed':[],'status':'precomposition_instances','role_addresses':[],'scope_open':open_scope}
    by_span={};all_mentions={}
    for t,_ in lanes:
        for c in (*t['bound'].values(),*([t['attachment_operand']] if t.get('attachment_operand') else [])):
            address=tuple(c['span']);k=decode(c['reference'])
            if address in all_mentions and decode(all_mentions[address]['reference'])!=k:return (),None
            all_mentions[address]=c
    for address,c in sorted(all_mentions.items()):
        k=decode(c['reference']);i=ix[address[0]];end=ends[address[1]]
        if (k.sort=='kind' and i>0 and low[i-1] in {'a','an','the'} and end>i
                and {'lexical_kind','delimited_nominal'}&set(c['basis']) and world.compatibility(k,'physical') is not False
                and k.name not in world.seed.get('mass_nouns',())):
            new=low[i-1] in {'a','an'}
            if new:
                trial.step+=1;trial.input_id=f'hypothetical:situation:{unit}:{address[0]}'
                trial.interpretation_refs.clear();trial.holes.clear()
                try:ref=trial.introduce(k.name,k.name,text=text,address=_source_address(world,unit,address))
                except Gap:return (),None
                refs=(ref,)
            else:
                # Only earlier introductions, never a witness from a future
                # clause. Keep every exact compatible antecedent in this lane.
                refs=tuple(r for r,_,_ in trial.candidates(k.name))
                if not refs or len(refs)>8:return (),None
            row={'unit':unit,'span':c['span'],'kind':encode(k)}
            if len(refs)==1:receipt['introduced' if new else 'resumed'].append({**row,'reference':encode(refs[0])})
            else:receipt.setdefault('ambiguous_references',[]).append({**row,'alternatives':[encode(r) for r in refs]})
        elif k.sort=='kind' and k.name not in world.seed.get('mass_nouns',()) and world.compatibility(k,'physical') is True:
            # An unresolved bare individual is not an independent witness.
            return (),None
        elif k.sort=='entity' and 'named_identity' in c['basis'] and k in trial.entities:
            refs=(k,)
            receipt['resumed'].append({'unit':unit,'span':c['span'],'kind':encode(Ref(trial.entities[k].kind,'kind')),'reference':encode(k)})
        else:refs=(k,)
        by_span[address]=refs
    if not receipt['introduced'] and not receipt['resumed'] and not receipt.get('ambiguous_references'):return (),None
    addresses=list(by_span);size=1
    for domain in by_span.values():size*=len(domain)
    if size>16:return (),None
    choices=[];selected=set();deferred=set()
    for t,_ in lanes:selected.update(map(tuple,t['selected']));deferred.update(map(tuple,t['deferred']))
    if len(lanes)>1:
        selected.update((w.start,w.end) for w in ts if str(w).casefold() in {'and',','})
        # Local attachment ownership was checked in each lane. No token
        # can disappear into an adjacent operation or an unowned connector.
        licensed={tuple(span) for t,_ in lanes for span in t.get('local_attachment',())}
        if {(w.start,w.end) for w in ts}-selected!=licensed:return (),None
    deferred-=selected
    partial=any(t['open_roles'] or t.get('local_attachment') or t.get('unknown_operation') for t,_ in lanes)
    if partial:
        receipt['partial_network']=True
        receipt['open_lanes']=[{'anchor':t['anchor'],'frame':t['frame'],
                                'open_roles':{r:t['requirements'][r] for r in t['open_roles']},
                                'attachment':t.get('local_attachment',()),**({'surface':dict(n.roles)['surface']} if t.get('unknown_operation') else {})}
                               for t,n in lanes if t['open_roles'] or t.get('local_attachment') or t.get('unknown_operation')]
    for branch in product(*(by_span[a] for a in addresses)):
        assignment=dict(zip(addresses,branch));nodes=[];role_addresses=[]
        try:
            for t,n in lanes:
                mapping={r:assignment[tuple(c['span'])] for r,c in t['bound'].items()}
                # The original typed variables survive at their exact role
                # addresses. They are not witnesses and are never bound by
                # a neighbouring conjunct merely because its operand fits.
                surface=low[ix[t['anchor'][0]]]
                values={**dict(n.roles),**mapping}
                body=(lexical_frame(trial,surface,n.predicate,values) if n.predicate in trial.seed['frames']
                      else atom(n.predicate,**values))
                if not constraints(trial,body):raise Gap('source_role_constraints')
                check_lexical_domains(trial,surface,mapping)
                if explicit_past_surface(trial,surface):body=Form('past',(body,))
                if t['open_roles']:
                    # Native unresolved_fragment is already opaque to positive
                    # projection. The nested frame retains all role constraints.
                    body=_open_source_role(body,mapping['subject'],text,t['anchor'])
                nodes.append(body)
                if t.get('local_attachment'):
                    a=t['local_attachment'][0][0];b=t['local_attachment'][-1][1]
                    operand=t.get('attachment_operand')
                    attachment_roles={'object':assignment[tuple(operand['span'])]} if operand else {}
                    nodes.append(atom('unresolved_fragment',subject=mapping['subject'],content=body,
                        surface=text[a:b],start=Number(a),end=Number(b),reason='source_local_spatial_attachment',**attachment_roles))
                    if operand:role_addresses.append({'role':'attachment_operand','span':operand['span'],'reference':encode(attachment_roles['object']),'marker':operand['marker']})
                role_addresses.extend({'role':role,'span':c['span'],'reference':encode(mapping[role]),**({'anchor':t['anchor']} if len(lanes)>1 else {})} for role,c in t['bound'].items())
        except (Gap,ValueError,TypeError,KeyError):
            # A failed branch cannot silently narrow an uncertain source.
            return (),None
        node=nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))
        provisional_spans={a for a,r in assignment.items() if r in trial.entities and trial.entities[r].provisional}
        choices.append(Choice(node,False,4.,True,text,tuple(sorted(selected)),tuple(sorted(deferred|provisional_spans)),open_scope,'source_situation',
            anchors=tuple(dict.fromkeys(r for r in assignment.values() if r in trial.entities)) if open_scope else ()))
        if len(choices)==1:receipt['role_addresses']=role_addresses
        if size>1:receipt.setdefault('role_alternatives',[]).append(role_addresses)
    if open_scope:
        trial.keep_fragment(choices[0].node,text,set(world.entities));receipt['provisional']=True
    elif partial and any(t.get('unknown_operation') or t.get('attachment_operand') for t,_ in lanes):
        from .situations import grounded_subtrees
        # Do not assert a witness introduced solely by an unresolved action.
        grounded=set.intersection(*({v for node,_ in grounded_subtrees(c.node) for a in atoms(node)
            for _,v in a.roles if isinstance(v,Ref)} for c in choices))
        trial.keep_fragment(choices[0].node,text,set(world.entities),grounded)
    if size>1:
        # A receipt must not present the first arbitrary branch as settled.
        common=[r for r in receipt['role_addresses'] if all(r in branch for branch in receipt['role_alternatives'])]
        receipt['role_addresses']=common
    if len(lanes)>1:receipt['operation_count']=len(lanes)
    world.__dict__.update(trial.__dict__)
    return tuple(choices),receipt


def _coordinated_source_lanes(world,ts,low,activation,terms):
    """Find independently owned matrix roles in a positive conjunction.

    This is a bounded native role join, not another lexical decoder. All
    anchors must be represented, all alternatives must agree locally, and
    every connector must delimit exactly two adjacent operation lanes.
    """
    from .model import decode,Var
    from .language import Grounder,ARTICLE,FUNCTION_WORDS
    from .reasoning import free_vars
    ix={t.start:i for i,t in enumerate(ts)};ends={t.end:i+1 for i,t in enumerate(ts)}
    anchors=sorted({tuple(x['span']) for x in activation.get('open_contracts',())})
    separators=[i for i,w in enumerate(low) if w=='and']
    if not anchors or not 1<=len(separators)<=7:return None
    boundaries=[-1,*separators,len(ts)]
    lanes=[];owned=set()
    for idx,(left,right) in enumerate(zip(boundaries,boundaries[1:])):
        left+=1
        if right<len(ts) and right>left and low[right-1]==',':right-=1
        local_anchors=[a for a in anchors if left<=ix[a[0]]<right]
        if len(local_anchors)>1:return None
        if not local_anchors:
            # An unfamiliar *coordinated* operation can use the same native
            # open-action constructor as an ordinary clause. Require a prior
            # controller and an exact, explicitly delimited object. Do not
            # invent an action sense from an arbitrary unowned suffix.
            if not lanes or right-left<3 or not low[left].isalpha() or low[left] in world.forms or low[left] in FUNCTION_WORDS or low[left] in world.seed['kinds'] or low[left] in world.seed['properties'] or low[left+1] not in ARTICLE:return None
            sub={**lanes[-1][0]['bound']['subject'],'inherited':True}
            subject=decode(sub['reference']);trial=world.fork()
            try:n=Grounder(trial).unknown_predicate(subject,low[left],ts[left+1:right],str(ts[left]),False,True)
            except (Gap,ValueError,TypeError,KeyError,WorkLimit):return None
            if not isinstance(n,Atom) or n.predicate!='unresolved_action' or free_vars(n) or set(dict(n.roles))!={'subject','object','surface'}:return None
            r=dict(n.roles);span=(ts[left+2].start,ts[right-1].end)
            if r['subject']!=subject or not isinstance(r['object'],Ref) or trial.entities!=world.entities or trial.claims!=world.claims:return None
            matches=[m for m in activation['mentions'] if tuple(m['span'])==span and decode(m['reference'])==r['object'] and 'delimited_nominal' in m['reasons']]
            if len(matches)!=1:return None
            m=matches[0];bound={'subject':sub,'object':{'reference':m['reference'],'span':m['span'],'basis':m['reasons']}}
            local={(ts[k].start,ts[k].end) for k in range(left,right)}
            anchor=(ts[left].start,ts[left].end)
            # Inherited subject selected spans are already owned by a prior lane.
            selected=local|{x for x in owned if sub['span'][0]<=x[0] and x[1]<=sub['span'][1]}
            lanes.append(({'anchor':anchor,'frame':n.predicate,'unknown_operation':True,'bound':bound,
                'open_roles':[],'requirements':{},'selected':tuple(sorted(selected)),'deferred':()},n))
            owned.update(local);continue
        anchor=local_anchors[0];j=ix[anchor[0]]
        candidates=[t for t in terms if tuple(t['anchor'])==anchor]
        # No assumption about an unsearched lexical frame or an open role.
        if {t['frame'] for t in candidates}!={f['frame'] for f in activation['open_contracts'] if tuple(f['span'])==anchor}:return None
        good=[]
        for t in candidates:
            n=decode(t['meaning']);bound=t['bound'];sub=bound.get('subject')
            if not isinstance(n,Atom) or sub is None or t['scope_tokens']:return None
            if any(not isinstance(v,Var if r in t['open_roles'] else Ref) for r,v in n.roles):return None
            if 'subject' in t['open_roles']:return None
            if any(c.get('fit') is False or c.get('reference_sources') or c.get('open_modifier') for c in bound.values()):return None
            a=ix[sub['span'][0]];b=ends[sub['span'][1]]
            if sub['inherited']:
                if idx==0 or j!=left or tuple(sub['span'])!=tuple(lanes[-1][0]['bound']['subject']['span']):return None
            elif not (a==left and b==j and b>a and 'named_identity' in sub['basis']) and (a!=left+1 or low[left] not in {'a','an','the'} or b!=j or b<=a or not {'lexical_kind','delimited_nominal'}&set(sub['basis'])):return None
            local={(ts[k].start,ts[k].end) for k in range(left,right)}
            selected=set(map(tuple,t['selected']))
            if selected-local-owned:return None
            if any(not (left<=ix[c['span'][0]]<right) for r,c in bound.items() if r!='subject'):return None
            missing=local-selected
            if missing:
                k=min(ix[x[0]] for x in missing)
                if k<=j or missing!={(w.start,w.end) for w in ts[k:right]}:return None
                attachment=_local_spatial_suffix(world,ts,low,activation,k,right)
                if not attachment:return None
                t={**t,'local_attachment':tuple(sorted(missing)),'attachment_operand':attachment}
            good.append((t,n))
        keys={(semantic_key(n),tuple((r,tuple(c['span'])) for r,c in sorted(t['bound'].items()))) for t,n in good}
        if len(keys)!=1:return None
        lanes.append(good[0]);owned.update(local)
    return lanes


def _retain_source_types(world,text,unit,group):
    """Expose explicit instance type evidence to subsequent source roles."""
    if not group or any(not c.lexical or c.scope_open or c.occurrence for c in group):return
    common=set.intersection(*(set(_positive_types(c.node)) for c in group))
    for subject,kind in common:
        if subject not in world.entities:continue
        node=atom('isa',subject=subject,kind=kind)
        if any(n==node for _,n,_ in world.assertions):continue
        world.step+=1;world.input_id=f'hypothetical:situation:type:{unit}'
        world.admit(node,text)


def bind_source_existentials(world,text,unit,group):
    """Address explicit positive source operands, never inferred witnesses.

    A native existential can describe an independently introduced participant
    while another source clause is still open. Only an exact indefinite noun
    span, unanimously owned by the retained native choices, supplies an address.
    No query or nonfactive descendant can create a participant through this gate.
    """
    from dataclasses import replace
    from .model import Var
    from .language import Grounder,FUNCTION_WORDS
    from .reasoning import free_vars,substitute
    from .transitions import role_shape
    receipt={'introduced':[],'resumed':[],'status':'unchanged','role_addresses':[]}
    if (world.chronological or not getattr(world,'situated_reading',False) or not group
            or text.rstrip().endswith('?') or any(c.source!=text or c.scope_open or c.occurrence or c.context_paths for c in group)):
        return group,receipt
    tokens=Grounder(world).tokens(text);low=[str(t).casefold() for t in tokens]
    spans={}
    def source_span(kind):
        if kind in spans:return spans[kind]
        words=kind.name.split();matches=[]
        for i,w in enumerate(low):
            end=i+1+len(words)
            if w not in {'a','an'} or low[i+1:end]!=words:continue
            # A matching head inside a longer, unparsed nominal is not the
            # exact source operand. Its restriction remains with the decoder.
            if end<len(tokens) and low[end].isalpha() and low[end] not in FUNCTION_WORDS and low[end] not in world.forms:continue
            matches.append((i,(tokens[i+1].start,tokens[end-1].end),end))
        spans[kind]=matches[0] if len(matches)==1 else None
        return spans[kind]
    def plans(choice):
        candidates={};blocked=set()
        def block(node,environment):
            blocked.update(environment[v][0] for v in free_vars(node) if v in environment)
        def walk(node,path=(),environment=None):
            environment={} if environment is None else environment
            if isinstance(node,Form):
                if node.op in {'and','contrast','past'}:
                    for i,child in enumerate(node.args):walk(child,(*path,'args',i),environment)
                elif node.op=='exists' and isinstance(node.domain,Ref) and node.domain.sort=='kind':
                    walk(node.args[0],(*path,'args',0),{**environment,node.var:(path,node.domain)})
                else:block(node,environment)
                return
            content=_qualified_source_content(node)
            if content is not None:
                walk(content,(*path,'roles','content'),environment)
                for role,value in node.roles:
                    if role!='content':block(value,environment)
                return
            if not isinstance(node,Atom):return
            spec=world.seed['frames'].get(node.predicate)
            if not spec or not role_shape(spec,dict(node.roles)):
                block(node,environment);return
            for role,value in node.roles:
                if isinstance(value,Var) and value in environment:
                    binder,kind=environment[value];span=source_span(kind)
                    if span is None:continue
                    start,address,end=span
                    if not all((token.start,token.end) in choice.selected for token in tokens[start:end]):continue
                    entry=candidates.setdefault(binder,{'kind':kind,'span':address,'roles':[]})
                    entry['roles'].append((path,node.predicate,role))
                else:block(value,environment)
        walk(choice.node)
        eligible={path:row for path,row in candidates.items() if path not in blocked}
        # Two binders cannot claim the same mention, including equal-looking
        # operands in different clauses. Keep those anonymous until grounded.
        return {(path,row['kind'],row['span'],tuple(sorted(row['roles'])))
                for path,row in eligible.items() if not any(path!=other and row['span'][0]<value['span'][1]
                    and value['span'][0]<row['span'][1] for other,value in eligible.items())}
    inventories=[plans(choice) for choice in group]
    common=set.intersection(*inventories)
    if not common:return group,receipt
    trial=world.fork();addresses={}
    try:
        for path,kind,span,roles in sorted(common,key=lambda row:(row[2],repr(row[0]))):
            prior=set(trial.entities)
            trial.step+=1;trial.input_id=f'hypothetical:situation:{unit}:{span[0]}'
            trial.interpretation_refs.clear();trial.holes.clear()
            reference=trial.introduce(kind.name,kind.name,text=text,address=_source_address(world,unit,span))
            addresses[path]=reference
            entry={'unit':unit,'span':span,'kind':encode(kind),'reference':encode(reference),'binder_path':list(path)}
            receipt['resumed' if reference in prior else 'introduced'].append(entry)
            receipt['role_addresses'].extend({'role':role,'frame':frame,'span':span,'reference':encode(reference),
                'source_native_path':list(native_path),'binder_path':list(path)} for native_path,frame,role in roles)
    except (Gap,ValueError,TypeError,KeyError,WorkLimit) as exc:
        return group,{'introduced':[],'resumed':[],'status':'source_existential_constraint_open','role_addresses':[],'reason':str(exc)}
    for row in receipt['role_addresses']:
        path=tuple(row['source_native_path']);projected=[];i=0
        while i<len(path):
            if path[:i] in addresses and path[i:i+2]==('args',0):i+=2
            else:projected.append(path[i]);i+=1
        row['native_path']=projected
    def rewrite(node,path=()):
        if isinstance(node,Form):
            if path in addresses:
                return rewrite(substitute(node.args[0],{node.var:addresses[path]}),(*path,'args',0))
            return Form(node.op,tuple(rewrite(child,(*path,'args',i)) for i,child in enumerate(node.args)),node.var,node.domain)
        if isinstance(node,Atom):return atom(node.predicate,**{role:rewrite(value,(*path,'roles',role)) for role,value in node.roles})
        return node
    out=[]
    try:
        for choice in group:
            node=rewrite(choice.node)
            if free_vars(node)!=free_vars(choice.node) or not constraints(trial,node):raise Gap('source_existential_constraint_open')
            out.append(replace(choice,node=node))
    except (Gap,ValueError,TypeError,KeyError,WorkLimit):
        return group,{'introduced':[],'resumed':[],'status':'source_existential_constraint_open','role_addresses':[]}
    world.__dict__.update(trial.__dict__)
    receipt['status']='source_existential_instances'
    return tuple(out),receipt


def situate_group(world,text,unit,group,activation):
    """Bind source-owned native participants independently of predicate closure.

    The existing World registry holds opaque and provisional witnesses too.
    The source mention owns an identity; knowing its category, every action,
    and every attachment is a separate dependency. No speculative operation
    or category is admitted to the durable journal by this projection.
    """
    from dataclasses import replace
    from .model import decode
    from .language import Grounder,unresolved,PRONOUN,proper_name_words,nominal_surface
    from .reasoning import free_vars
    from .transitions import state_rows
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    receipt={'introduced':[], 'resumed':[], 'status':'unchanged','role_addresses':[]}
    if not group or text.rstrip().endswith('?'):return group,receipt
    source_holes={'source_role_unbound','source_predicate_modifier_scope','source_local_spatial_attachment'}
    def matrix(n):
        if isinstance(n,Form) and n.op in {'and','contrast','past','exists'}:
            return tuple(a for part in n.args for a in matrix(part))
        content=_qualified_source_content(n)
        if content is not None:return matrix(content)
        if isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate in {'state','unresolved_property'}:return matrix(n.args[0])
        if isinstance(n,Atom) and n.predicate=='unresolved_fragment' and dict(n.roles).get('reason') in source_holes:
            return (n,*matrix(dict(n.roles).get('content')))
        return (n,) if isinstance(n,Atom) else ()
    def external_vars(n):
        if isinstance(n,Atom) and n.predicate=='unresolved_fragment':return frozenset()
        if isinstance(n,Form):
            variables=frozenset().union(*(external_vars(child) for child in n.args))
            if n.domain is not None:variables|=external_vars(n.domain)
            return variables-{n.var} if n.var is not None else variables
        return free_vars(n)
    roots=[matrix(c.node) for c in group]
    if any(not ns for ns in roots) or any(c.occurrence or external_vars(c.node) or c.context_paths for c in group):return group,receipt
    if any(n.predicate in {'designation','definition','inquiry'} for ns in roots for n in ns):return group,receipt
    blocked=SCOPE|JOIN|set(world.seed['modal_forms'])|set(world.seed['non_head_modifiers'])|{'"','“','”',"'",'according','suppose','imagine','perhaps','maybe','probably','fiction','story','dream',';','?'}
    def state_scope(n):
        if isinstance(n,Atom):return n.predicate in {'state','unresolved_property'}
        return isinstance(n,Form) and n.op in {'and','past','not'} and all(state_scope(x) for x in n.args)
    transparent={'and','not'} if all(state_scope(c.node) for c in group) else {'and'}
    def factive_siblings(n):
        if isinstance(n,Form) and n.op in {'and','contrast'}:
            return all(factive_siblings(ch) for ch in n.args)
        if isinstance(n,Form) and n.op in {'past','not'} and len(n.args)==1:
            return factive_siblings(n.args[0])
        content=_qualified_source_content(n)
        if content is not None:return factive_siblings(content)
        return isinstance(n,Atom) and n.predicate in {*world.seed['frames'],'state','isa','has','in'} and all(not isinstance(v,(Atom,Form)) for _,v in n.roles)
    if all(not c.scope_open and c.lexical and not c.deferred and isinstance(c.node,Form) and c.node.op in {'and','contrast'} and factive_siblings(c.node) for c in group):
        transparent|={'but','not'}
    scope_blocked=bool(set(low)&(blocked-transparent))
    def matrix_named_owners(node):
        if isinstance(node,Form) and node.op in {'and','contrast','past'}:
            return set().union(*(matrix_named_owners(child) for child in node.args))
        content=_qualified_source_content(node)
        if content is not None:return matrix_named_owners(content)
        if not isinstance(node,Atom):return set()
        roles=dict(node.roles)
        if node.predicate=='unresolved_fragment' and roles.get('reason')=='attribution_modifier_scope':
            return matrix_named_owners(roles.get('content'))
        if node.predicate not in {spec['frame'] for spec in world.seed.get('clause_frames',{}).values()}:return set()
        from .relational import description_bearer
        owner=roles.get('subject');owner=description_bearer(world,owner) if isinstance(owner,Atom) else owner
        return {owner} if isinstance(owner,Ref) else set()
    named_owners=set.intersection(*(matrix_named_owners(c.node) for c in group)) if scope_blocked else set()
    if scope_blocked and not named_owners:return group,receipt
    complete=all(c.lexical and not c.scope_open and not unresolved(c.node) for c in group)
    occurrences={}
    def referential_head(value):
        # State restrictions keep the same native bearer. Address only that
        # head, never a different reference appearing inside the condition.
        if isinstance(value,Atom) and value.predicate=='state_restriction':
            from .relational import description_bearer
            return description_bearer(world,value)
        if isinstance(value,Atom) and value.predicate=='restricted':
            roles=dict(value.roles);head=roles.get('subject');content=roles.get('content')
            pending=(isinstance(head,Atom) and head.predicate=='unresolved_nominal' or
                isinstance(content,Atom) and content.predicate=='unresolved_fragment' and
                str(dict(content.roles).get('reason','')).startswith('nominal_relation_'))
            return referential_head(head) if pending else None
        if isinstance(value,Atom) and value.predicate=='unresolved_nominal':
            identity=dict(value.roles).get('identity')
            return identity if isinstance(identity,Ref) else None
        return value if isinstance(value,Ref) else None
    role_kinds={head for ns in roots for n in ns for role,v in n.roles
                if role in {'subject','object','destination','place','source','origin','recipient','location','owner'}
                and isinstance(head:=referential_head(v),Ref) and head.sort=='kind'}
    if scope_blocked:role_kinds&=named_owners
    for i,w in enumerate(low[:-1]):
        if scope_blocked:break
        if w not in {'a','an','the'}:continue
        mentions=list(activation.get('mentions',()))
        # A native clause can own a nominal boundary even while its verb is
        # unknown. Lexical activation alone cannot see that boundary and may
        # include the unknown verb in its noun hypothesis. Match the exact
        # role label back to its original span; never use a familiar suffix.
        for end in range(i+2,min(len(ts),i+5)+1):
            label=nominal_surface(low[i+1:end]);kind=Ref(label,'kind')
            if kind in role_kinds:
                span=(ts[i+1].start,ts[end-1].end)
                if not any(tuple(m['span'])==span and decode(m['reference'])==kind for m in mentions):
                    mentions.append({'span':span,'reference':encode(kind),'surface':text[span[0]:span[1]],'reasons':['native_owned_nominal']})
        for m in mentions:
            if m['span'][0]!=ts[i+1].start or m['span'][1]<ts[i+1].end:continue
            if not {'lexical_kind','delimited_nominal','contextual_nominal','native_owned_nominal'}&set(m['reasons']):continue
            k=decode(m['reference'])
            if k.sort!='kind' or k.name in world.seed.get('mass_nouns',()) or world.compatibility(k,'physical') is False:continue
            occurrences.setdefault(k,[]).append((i,m,w))
    # Native roots already identify a source nominal. A capitalized unknown
    # label can be an opaque proper name in the situated profile; no assumed
    # person/physical classification is attached to it.
    reserved=set(world.seed['kinds'])|set(world.forms)|PRONOUN
    for k in role_kinds:
        if k in occurrences or k.name in reserved or Grounder(world).singular(k.name)!=k.name:continue
        hits=[(i,end) for i in range(len(ts)) for end in range(i+1,min(len(ts),i+12)+1)
              if nominal_surface(low[i:end])==k.name and proper_name_words(ts[i:end])]
        if len(hits)==1:
            i,end=hits[0]
            if i and low[i-1] in {'a','an','the'}:continue
            occurrences[k]=[(i,{'span':(ts[i].start,ts[end-1].end),'reference':encode(k),'surface':nominal_surface(ts[i:end]),'reasons':['source_name']},'name')]
    if not occurrences:
        _retain_source_types(world,text,unit,group)
        return group,receipt
    plans=[]
    for kind,mentions in occurrences.items():
        if len(mentions)!=1:continue
        i,m,determiner=mentions[0];span=tuple(m['span']);owned=[]
        for ns,c in zip(roots,group):
            matches=[]
            for n in ns:
                for role,v in n.roles:
                    if role not in {'subject','object','destination','place','source','origin','recipient','location','owner'}:continue
                    v=referential_head(v)
                    if v==kind or isinstance(v,Ref) and v.sort=='entity' and v in world.entities and (world.entities[v].kind==kind.name or world.entities[v].label==kind.name):matches.append((n.predicate,role,v))
            if not matches or not all((t.start,t.end) in c.selected for t in ts if span[0]<=t.start and t.end<=span[1]):break
            if determiner!='name' and (ts[i].start,ts[i].end) not in c.selected:break
            if any(v in {r for _,r in c.bindings} for _,_,v in matches):break
            owned.append(matches)
        if len(owned)!=len(group):continue
        # An indefinite classification is a generic category statement, not
        # an instance declaration. A definite or named classification instead
        # enriches its already addressed episode identity.
        classification=any(pred=='isa' for matches in owned for pred,_,_ in matches)
        if classification and (determiner in {'a','an'} or determiner=='name' and not world.candidates(kind.name)):continue
        if determiner in {'the','name'}:
            refs=tuple(r for r,_,_ in world.candidates(kind.name))
            if len(refs)>1:continue
            if refs:ref=refs[0]
            elif determiner=='name':ref=None
            else:continue
        else:
            # A source existential may already have allocated this exact
            # article/head address. Reuse its participant without recording
            # another introduction or advancing the source clock again.
            existing={v for matches in owned for _,_,v in matches}
            ref=next(iter(existing)) if len(existing)==1 else None
            if (ref not in world.entities or world.traces[world.entities[ref].introduction].input_id
                    !=f'hypothetical:situation:{unit}:{span[0]}'):ref=None
        plans.append((kind,m,determiner,ref,tuple(sorted({(pred,role) for matches in owned for pred,role,_ in matches}))))
    if not plans:
        _retain_source_types(world,text,unit,group)
        return group,receipt
    trial=world.fork();mapping={};created=[]
    for kind,m,determiner,ref,roles in plans:
        new=ref is None
        if new:
            trial.step+=1;trial.input_id=f'hypothetical:situation:{unit}:{m["span"][0]}'
            trial.interpretation_refs.clear();trial.holes.clear()
            ref=trial.introduce(m.get('surface',kind.name),'entity' if determiner=='name' else kind.name,text=text,named=determiner=='name',address=_source_address(world,unit,m['span']))
            created.append(ref)
        mapping[kind]=ref
        entry={'unit':unit,'span':m['span'],'kind':encode(kind),'reference':encode(ref)}
        receipt['introduced' if new else 'resumed'].append(entry)
        receipt['role_addresses'].extend({'role':role,'frame':pred,'span':m['span'],'reference':encode(ref)} for pred,role in roles)
    def rewrite(n):
        if isinstance(n,Form):return Form(n.op,tuple(rewrite(x) for x in n.args),n.var,n.domain)
        if not isinstance(n,Atom):return n
        if n.predicate=='unresolved_nominal' and dict(n.roles).get('identity') in mapping:
            r=dict(n.roles);bearer=mapping[r['identity']]
            # The lexical category remains a category. Address its particular
            # source bearer alongside the pending description, not by changing
            # the category's sort or asserting the candidate head.
            return atom('restricted',subject=bearer,content=atom('unresolved_fragment',
                subject=bearer,content=n,surface=r['surface'],reason='source_nominal_description_open'))
        return atom(n.predicate,**{role:rewrite(value) if isinstance(value,(Atom,Form)) else mapping.get(value,value) if role in {'subject','object','destination','place','source','origin','recipient','location','owner'} else value for role,value in n.roles})
    out=[]
    for c in group:
        node=rewrite(c.node)
        if not constraints(trial,node):return group,{'introduced':[],'resumed':[],'status':'native_constraint_open'}
        open_refs={r for r in mapping.values() if trial.entities[r].provisional}
        dependencies=tuple(tuple(m['span']) for kind,m,_,_,_ in plans if mapping[kind] in open_refs)
        out.append(replace(c,node=node,anchors=tuple(dict.fromkeys(mapping.values())) if c.scope_open else (),deferred=tuple(dict.fromkeys((*c.deferred,*dependencies)))))
    if created and not complete:
        from .situations import grounded_subtrees
        grounded=set.intersection(*({v for node,_ in grounded_subtrees(c.node) for a in atoms(node)
            for _,v in a.roles if isinstance(v,Ref)} for c in out))
        trial.keep_fragment(out[0].node,text,set(world.entities),grounded)
    # Definite classification is useful immediately to later source roles.
    # This is only the speculative source context; the regular graph retains
    # the original unit and its provenance and reconstructs it on correction.
    _retain_source_types(trial,text,unit,out)
    world.__dict__.update(trial.__dict__)
    receipt['status']='source_local_instances'
    return tuple(out),receipt


def bind_source_descriptions(world,text,unit,group,receipt,prior_groups=()):
    """Address concrete bearers of positive, source-owned descriptions.

    Keep the descriptive tree as evidence. Allocate only at an explicit
    article/head address, never by equality with another description. Other
    scopes and unowned/ambiguous attachments remain with the original reader.
    """
    from dataclasses import replace
    from .model import decode
    from .language import Grounder,unresolved
    from .relational import description_role_owned,description_bearer,described_terms,description_matches
    from .reasoning import free_vars
    from .grounding import condition_bearer
    if len(group)!=1:return group,receipt
    c=group[0];root=c.node
    if c.occurrence or c.scope_open or not c.lexical or c.deferred or c.context_paths or unresolved(root) or free_vars(root):return group,receipt
    past=isinstance(root,Form) and root.op=='past'
    body=root.args[0] if past else root
    if not isinstance(body,Atom) or body.predicate in {'isa','designation','definition'}:return group,receipt
    spec=world.seed['frames'].get(body.predicate,{})
    if body.predicate not in {'has','state'} and not spec:return group,receipt
    if body.predicate!='state' and not any(isinstance(v,Ref) and v in world.entities for _,v in body.roles):return group,receipt
    if not any(isinstance(v,Atom) and v.predicate in {'filled','state_restriction'} or isinstance(v,Ref) and (v.sort=='kind' and "'s " in v.name or v in world.entities and ' ' in world.entities[v].kind) for _,v in body.roles):return group,receipt
    ts=Grounder(world).tokens(text);low=[str(t).casefold() for t in ts]
    trial=world.fork();g=Grounder(trial);created=[];used={tuple(r['span']) for key in ('introduced','resumed') for r in receipt.get(key,())};properties=[]
    # Earlier units contribute only their shared lexical roots. No best-path
    # guess is written into the new source identity registry.
    prior=[]
    for choices in prior_groups:
        if not choices or any(not x.lexical or x.scope_open or x.occurrence or x.deferred or unresolved(x.node) for x in choices):continue
        if len({semantic_key(x.node) for x in choices})==1:prior.append(choices[0].node)
    descriptions=[v for role,v in body.roles if isinstance(v,Atom) and v.predicate in {'filled','state_restriction'} and description_role_owned(world,body,role)]
    # In a single recursive operand, the native constructor owns an ordered
    # bearer/content tree. Repeated heads must match every explicit source
    # address in that order; across independent roles the order is not known.
    def head_counts(v,owned=True):
        if isinstance(v,Ref):return [v] if owned else []
        if not isinstance(v,Atom):return []
        r=dict(v.roles)
        if v.predicate=='filled':return head_counts(r['subject'])+head_counts(r['content'],False)
        if v.predicate=='state_restriction':return head_counts(r['subject'],owned)
        return []
    from collections import Counter
    counts=Counter(k for v in descriptions for k in head_counts(v))
    def addresses(kind):
        words=kind.name.split();hits=[]
        for j,w in enumerate(low[:-1]):
            if w not in {'a','an','the'}:continue
            k=j+1
            while k<len(low) and low[k] in trial.seed['properties'] and low[k] not in trial.seed['kinds']:k+=1
            if low[k:k+len(words)]!=words or k+len(words)>len(ts):continue
            span=(ts[j+1].start,ts[k+len(words)-1].end)
            if all((t.start,t.end) in c.selected for t in ts[j:k+len(words)]):hits.append((span,w))
        return [h for h in hits if h[0] not in used]
    def address(kind):
        hits=addresses(kind)
        if len(hits)==1:return hits[0]
        if hits and len(descriptions)==1 and len(hits)==counts[kind] and all(a in {'a','an'} for _,a in hits):return hits[0]
        return None
    def bearer(value):
        if not isinstance(value,Ref) or value.sort!='kind' or value.name in trial.seed.get('mass_nouns',()) or trial.compatibility(value,'physical') is not True:return value
        hit=address(value)
        if not hit:return value
        counts[value]-=1
        span,article=hit
        if span in used:raise Gap('recursive_description_address_overlap')
        used.add(span)
        if article=='the':
            refs=trial.candidates(value.name)
            if len(refs)!=1:raise Gap('recursive_description_reference_open')
            return refs[0][0]
        trial.step+=1;trial.input_id=f'hypothetical:situation:{unit}:{span[0]}'
        trial.interpretation_refs.clear();trial.holes.clear()
        ref=trial.introduce(value.name,value.name,text=text,address=_source_address(world,unit,span))
        created.append({'unit':unit,'span':span,'kind':encode(value),'reference':encode(ref)})
        return ref
    def visit(value,owned=False,outer=True):
        if isinstance(value,Ref):return bearer(value) if owned else value
        if not isinstance(value,Atom):return value
        r=dict(value.roles)
        if outer and value.predicate in {'filled','state_restriction'}:
            head=description_bearer(trial,value)
            hit=address(head) if isinstance(head,Ref) and head.sort=='kind' else None
            if hit and hit[1]=='the':
                matches={t for t in described_terms(trial,prior) if description_matches(trial,value,t)}
                if len(matches)==1:return next(iter(matches))
                if len(matches)>1 or trial.candidates(head.name):raise Gap('recursive_description_reference_open',{'description':encode(value),'alternatives':[encode(t) for t in sorted(matches,key=repr)],'span':hit[0]})
        if value.predicate=='filled':
            # The container is a concrete bearer; mass contents keep their
            # descriptive meaning. An explicitly marked nested container
            # receives its own independent address.
            return atom('filled',subject=visit(r['subject'],True,False),content=visit(r['content'],False,True))
        if value.predicate=='state_restriction':
            original=r['subject'];subject=visit(original,owned,False)
            def replace_bearer(n):
                if n==original:return subject
                if isinstance(n,Atom):return atom(n.predicate,**{k:replace_bearer(v) for k,v in n.roles})
                if isinstance(n,Form):return Form(n.op,tuple(replace_bearer(x) for x in n.args),n.var,n.domain)
                return n
            condition=replace_bearer(r['condition'])
            ref=description_bearer(trial,subject)
            if isinstance(ref,Ref) and ref in trial.entities and condition_bearer(condition)==subject:
                # Only a local adjective state of this actual bearer, not a
                # generic property of a substance/category or another role.
                n=condition
                if isinstance(n,Atom) and n.predicate=='state':properties.append(atom('state',**{**dict(n.roles),'subject':ref}))
                elif isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate=='state':properties.append(Form('not',(atom('state',**{**dict(n.args[0].roles),'subject':ref}),)))
            return atom('state_restriction',subject=subject,condition=condition)
        return value
    try:
        values={role:visit(v,True) if isinstance(v,Atom) and description_role_owned(world,body,role) else v for role,v in body.roles}
        # Resolve source-side genitives through the same association lookup
        # used by questions. Only common earlier positive has roots enter a
        # disposable trial; none is newly admitted to the base World.
        from .language import nominal_surface
        def positive_has(n):
            if isinstance(n,Form) and n.op=='and':
                for child in n.args:yield from positive_has(child)
            elif isinstance(n,Atom) and n.predicate=='has':yield n
        owned_refs=False
        for role,v in list(values.items()):
            if not isinstance(v,Ref) or v.sort!='kind' or "'s " not in v.name or not description_role_owned(world,body,role):continue
            spans=[ts[i:j] for i in range(len(ts)) for j in range(i+1,len(ts)+1) if nominal_surface(low[i:j])==v.name.replace("'s "," ' s ")]
            if len(spans)!=1:continue
            chunk=spans[0];start=ts.index(chunk[0]);chunk=ts[start-1:start]+chunk if start and low[start-1]=='the' else chunk
            probe=trial.fork();gg=Grounder(probe)
            try:
                for p in prior:
                    for h in positive_has(p):probe.admit(h,'source-owned association')
                resolved=gg.np(chunk,text,query=True,allow_new=False)
                if resolved in trial.entities:values[role]=resolved;owned_refs=True
                else:raise Gap('recursive_description_reference_open')
            except Gap as exc:
                if str(exc)!='missing_possession':raise Gap('recursive_description_reference_open') from exc

        # Earlier role-lane composition can already own a compound instance
        # (blue box). Use its exact source mention, never a category-wide
        # inference or a state learned from a later occurrence.
        direct={v for _,v in body.roles if isinstance(v,Ref) and v in trial.entities}
        for row in receipt.get('introduced',()):
            ref=decode(row['reference'])
            if ref not in direct:continue
            kind=trial.entities[ref].kind;words=kind.split()
            if kind in trial.seed['kinds'] or len(words)<2:continue
            prefix=[]
            while words and words[0] in trial.seed['properties'] and words[0] not in trial.seed['kinds']:prefix.append(words.pop(0))
            if not prefix or ' '.join(words) not in trial.seed['kinds']:continue
            if text[row['span'][0]:row['span'][1]].casefold()!=kind:continue
            for word in prefix:
                n=g.pred(ref,['is',word],text,False,True)
                if condition_bearer(n)==ref and not unresolved(n) and constraints(trial,n):properties.append(n)
        if body.predicate=='state' and isinstance(values.get('subject'),Atom):
            ref=description_bearer(trial,values['subject'])
            if ref in trial.entities:properties.append(atom('state',**{**values,'subject':ref}))
        rewritten=atom(body.predicate,**values)
        if not created and not properties and not owned_refs and rewritten==body:return group,receipt
        nodes=list(dict.fromkeys((rewritten,*properties)))
        if past:nodes=[Form('past',(n,)) for n in nodes]
        node=nodes[0] if len(nodes)==1 else Form('and',tuple(nodes))
        if not constraints(trial,node):return group,receipt
    except Gap as exc:
        if str(exc)=='recursive_description_reference_open':
            alternatives=[decode(n) for n in exc.detail.get('alternatives',())]
            if (body.predicate=='state' and 1<len(alternatives)<=16
                    and dict(body.roles).get('subject')==decode(exc.detail['description'])):
                branches=[];refs=[]
                for term in alternatives:
                    ref=description_bearer(world,term);refs.append(ref)
                    n=atom('state',**{**dict(body.roles),'subject':ref})
                    if not constraints(world,n):break
                    branches.append(replace(c,node=Form('past',(n,)) if past else n))
                if len(branches)==len(alternatives):
                    return tuple(branches),{**receipt,'status':'recursive_description_ambiguous',
                        'ambiguous_references':[{'span':exc.detail['span'],'alternatives':[encode(r) for r in refs]}]}
            # Retain the literal description and its unresolved dependency;
            # never assert a state of the kind when its individual is open.
            return (replace(c,node=atom('unresolved_fragment',surface=text,content=root,reason='recursive_description_reference_open'),scope_open=True),),{**receipt,'status':'recursive_description_reference_open'}
        return group,receipt
    except (ValueError,TypeError,KeyError):return group,receipt
    world.__dict__.update(trial.__dict__)
    receipt={**receipt,'introduced':[*receipt.get('introduced',()),*created],
             'descriptive_addresses':created,'local_modifier_states':[encode(n) for n in properties]}
    return (replace(c,node=node),),receipt


def situated_query(world,question,node):
    """Existentially bind explicitly indefinite *instance* participants.

    Preserve native query scope and kind classifications. Quantification is
    not substitution of an arbitrary recent referent. Restrict to a direct
    matrix or its existing past/existential wrapper.
    """
    from .model import Var
    from .language import Grounder
    from .reasoning import free_vars
    from collections import Counter
    ts=Grounder(world).tokens(question);low=[str(t).casefold() for t in ts]
    # A narrated past relationship is not an executed occurrence. A simple
    # WH selection addresses the existing native role, including a kind or
    # substance when that is what the source actually describes. Preserve
    # situation links, qualifiers, explicit occurrence and chronology queries.
    if not world.chronological and isinstance(node,Atom) and node.predicate=='situation' and len(low)>1 and low[0] in {'what','who','where'} and low[1] in {'do','does','did'}:
        r=dict(node.roles);content=r.get('content');mode=r.get('mode')
        if isinstance(content,Atom) and (isinstance(mode,Var) or mode=='occurrence' and low[1]=='did') and any(v.name=='answer' for v in free_vars(content)):
            roles=dict(content.roles)
            # Possession is a native relation, not an executed frame. The
            # same narrated-role projection applies to its described value.
            spec=world.seed['frames'].get(content.predicate,{})
            required=spec.get('roles')
            allowed=set(required or ())|set(spec.get('adjuncts',{}))
            if content.predicate=='has':required=allowed={'subject','object'}
            if required is not None and set(required)<=set(roles)<=allowed:
                body=atom(content.predicate,**{k:Var(v.name,'any') if isinstance(v,Var) and v.sort=='entity' else v for k,v in roles.items()})
                node=Form('past',(body,)) if low[1]=='did' else body
    if not any(w in {'a','an'} for w in low):return node
    root=node
    while isinstance(root,Form) and root.op in {'exists','past','not'}:root=root.args[0]
    if not isinstance(root,Atom) or root.predicate in {'isa','designation'}:return node
    # Two explicit indefinite mentions may refer to the same category but
    # occupy different native roles. Quantify the roles independently; do
    # not collapse them into a single variable or invent distinctness.
    eligible=Counter(v.name for _,v in root.roles if isinstance(v,Ref) and v.sort=='kind')
    pairs=[]
    for role,v in root.roles:
        if not isinstance(v,Ref) or v.sort!='kind':continue
        # Match the complete nominal address, rather than just the token
        # following an article. Repeated identical roles still receive
        # separate binders; an unmarked occurrence keeps the reading open.
        phrase=[str(t).casefold() for t in Grounder(world).tokens(v.name)]
        if not phrase:continue
        spans=[i for i in range(len(low)-len(phrase)+1) if low[i:i+len(phrase)]==phrase]
        marked=[i for i in spans if i and low[i-1] in {'a','an'}]
        if (len(marked)==eligible[v.name]==len(spans)
                and (world.compatibility(v,'physical') is True or any(e.kind==v.name for e in world.entities.values()))
                and v.name not in world.seed.get('mass_nouns',())):
            pairs.append((role,v,Var('@situated:'+role,'entity')))
    # Recursive description operands are patterns, not witnesses. Quantify
    # their explicitly marked concrete bearers through the same native
    # existential domain as the direct matrix role. Keep substance and
    # conceptual-role operands unchanged. A state condition shares its
    # own bearer's variable, not a second existential.
    from .relational import description_role_owned
    nested=[];spec=world.seed['frames'].get(root.predicate,{})
    def pattern(v,path,owned=False):
        if isinstance(v,Ref):
            if not owned or v.sort!='kind' or v.name in world.seed.get('mass_nouns',()) or not world.candidates(v.name):return v
            words=v.name.split();marked=False
            for i,w in enumerate(low[:-1]):
                if w not in {'a','an'}:continue
                j=i+1
                while j<len(low) and low[j] in world.seed['properties'] and low[j] not in world.seed['kinds']:j+=1
                if low[j:j+len(words)]==words:marked=True;break
            if not marked:return v
            var=Var('@situated:'+path,'entity');nested.append((path,v,var));return var
        if not isinstance(v,Atom):return v
        r=dict(v.roles)
        if v.predicate=='filled':return atom('filled',subject=pattern(r['subject'],path+'.subject',True),content=pattern(r['content'],path+'.content'))
        if v.predicate=='state_restriction':
            before=r['subject'];after=pattern(before,path+'.subject',owned)
            def rebind(n):
                if n==before:return after
                if isinstance(n,Atom):return atom(n.predicate,**{k:rebind(x) for k,x in n.roles})
                if isinstance(n,Form):return Form(n.op,tuple(rebind(x) for x in n.args),n.var,n.domain)
                return n
            return atom('state_restriction',subject=after,condition=rebind(r['condition']))
        return v
    values={k:pattern(v,k,True) if isinstance(v,Atom) and description_role_owned(world,root,k) else v for k,v in root.roles}
    local_conditions=[]
    if node==root and root.predicate=='has':
        # A present possession question may select the same known witness
        # using independently stated present properties. Past descriptions
        # are not combined across narrated times.
        from .relational import description_bearer
        from .grounding import condition_bearer
        from .reasoning import substitute
        obj=values.get('object')
        while isinstance(obj,Atom) and obj.predicate=='state_restriction':
            r=dict(obj.roles);bearer=description_bearer(world,r['subject']);condition=r['condition']
            if not (isinstance(bearer,Var) or bearer in world.entities) or condition_bearer(condition)!=r['subject']:break
            if not isinstance(condition,Atom) or condition.predicate!='state':break
            local_conditions.append(atom('state',**{**dict(condition.roles),'subject':bearer}));obj=r['subject']
        if local_conditions:values['object']=obj
        # An older direct-role constructor can retain a compound kind for
        # identity retrieval. Known adjectives in a current question are
        # state conditions, not permanent taxonomic properties.
        for i,(role,kind,var) in enumerate(pairs):
            if role!='object' or kind.name in world.seed['kinds']:continue
            words=kind.name.split();prefix=[]
            while words and words[0] in world.seed['properties'] and words[0] not in world.seed['kinds']:prefix.append(words.pop(0))
            head=' '.join(words)
            if prefix and head in world.seed['kinds']:
                g=Grounder(world.fork());conditions=[g.pred(var,['is',word],question,True,True) for word in prefix]
                if all(condition_bearer(x)==var for x in conditions):
                    pairs[i]=(role,Ref(head,'kind'),var);local_conditions.extend(conditions)
    def rewrite(n):
        if n==root:
            body=atom(n.predicate,**{**values,**{role:var for role,_,var in pairs}})
            return Form('and',(body,*local_conditions)) if local_conditions else body
        if isinstance(n,Form) and n.op in {'exists','past','not'}:return Form(n.op,(rewrite(n.args[0]),),n.var,n.domain)
        return n
    result=rewrite(node)
    for _,kind,var in reversed((*pairs,*nested)):result=Form('exists',(result,),var,kind)
    return result


def semantic_dependencies(world,groups,source_rows,*,limit=512):
    """Read-only identity/role projection of the existing native source graph.

    No second memory or evidence authority is created. Every entry points to
    a source unit, native root and its scope. Open roles and opaque operations
    remain attached to the same identity as independently understood facts.
    """
    from .model import decode,Var
    by_unit={r['index']:r for r in source_rows};entries={};origins={};edges=[]
    out={'identities':[],'dependencies':edges,'reference_domains':[],
         'checks':0,'exhausted':False,'asserted':False}
    def identity(ref):
        if not isinstance(ref,Ref) or ref.sort not in {'entity','kind','agent'}:return None
        if ref not in entries:
            ent=world.entities.get(ref)
            entries[ref]={'reference':encode(ref),'label':ent.label if ent else ref.name,
                'kind':ent.kind if ent else ref.name if ref.sort=='kind' else 'entity',
                'status':'provisional' if ent and ent.provisional else 'opaque' if ent and ent.kind not in world.seed['kinds'] or ent and ent.kind=='entity' else 'grounded' if ent else 'concept',
                'source_units':[],'mentions':[],'roles':[],'open_dependencies':[]}
        return entries[ref]
    for row in source_rows:
        scene=row.get('source_activation',{}).get('situated_identity',{})
        for mode in ('introduced','resumed'):
            for mention in scene.get(mode,()):
                ref=decode(mention['reference']);entry=identity(ref)
                if entry is None:continue
                item={'unit':row['index'],'span':mention['span'],'mode':mode}
                if item not in entry['mentions']:entry['mentions'].append(item)
                if mode=='introduced':origins.setdefault(ref,[]).append(row['index'])
    def add_dependency(unit,ref,reference_domain=None):
        for prior in origins.get(ref,()):
            if prior>=unit:continue
            edge={'unit':unit,'depends_on':prior,'kind':'identity','reference':encode(ref)}
            if reference_domain is not None:
                edge.update(conditional=True,variable=reference_domain['variable'],span=reference_domain['span'])
            if edge not in edges:edges.append(edge)
    def walk(node,scope=(),path=(),governors=(),bound=frozenset()):
        if isinstance(node,Form):
            local=bound|{node.var} if node.var is not None else bound
            for i,part in enumerate(node.args):
                yield from walk(part,scope if node.op=='and' else (*scope,node.op),(*path,'args',i),governors,local)
            if isinstance(node.domain,(Atom,Form)):
                yield from walk(node.domain,(*scope,node.op+':domain'),(*path,'domain'),governors,local)
        elif isinstance(node,Atom):
            yield node,scope,path,governors,bound
            inherited=governors
            if node.predicate.startswith('unresolved'):
                roles=dict(node.roles)
                spans=[]
                if isinstance(roles.get('start'),Number) and isinstance(roles.get('end'),Number):
                    spans=[[int(roles['start'].value),int(roles['end'].value)]]
                inherited=(*governors,{'kind':'meaning','surface':roles.get('surface'),
                    'reason':roles.get('reason',node.predicate),'native_path':list(path),
                    'source_spans':spans,'meaning':encode(node),'scope':list(scope),
                    'lexically_resolved':False})
            for role,value in node.roles:
                if isinstance(value,(Atom,Form)):
                    yield from walk(value,(*scope,node.predicate+':'+role),(*path,'roles',role),inherited,bound)
    for unit,group in enumerate(groups):
        row=by_unit.get(unit,{})
        situated=row.get('source_activation',{}).get('situated_identity',{})
        addresses=situated.get('role_addresses',())
        common_atoms=set.intersection(*({(semantic_key(n),scope) for n,scope,_,_,_ in walk(c.node)} for c in group)) if group else set()
        domains={}
        for choice in group:
            for pronoun,ref in choice.bindings:domains.setdefault(pronoun,set()).add(ref)
        factored={}
        for choice in group:
            native_domains={}
            for domain in choice.reference_domains:
                addresses_for_domain=[(span,pronoun) for span,pronoun,value in choice.binding_spans
                                      if value==domain.variable]
                # Only the constructor's consumed exact addresses license a
                # candidate mention. A label match never invents one.
                for span,pronoun in addresses_for_domain:
                    receipt={'unit':unit,'surface':domain.label,'span':list(span),
                        'variable':encode(domain.variable),'expected':domain.expected,
                        'candidates':[encode(r) for r,_,_ in domain.candidates],
                        'status':'ambiguous' if len(domain.candidates)>1 else 'deferred',
                        'basis':'native_factored_reference','native_root_retained':True,
                        'identity_resolved':False,'joint_assignments_searched':0,
                        'joint_satisfiability':'unverified','asserted':False,'native_uses':[]}
                    previous=factored.get(domain.variable)
                    if previous is not None and previous['candidates']==receipt['candidates']:
                        receipt=previous
                    else:factored[domain.variable]=receipt
                    native_domains[domain.variable]=(domain,receipt)
            for node,scope,path,governors,bound in walk(choice.node):
                if out['checks']>=limit:out['exhausted']=True;break
                out['checks']+=1;roles=dict(node.roles)
                # Compare the actual local native terms across alternatives.
                # A definite role can be ambiguous without a pronoun binding;
                # an independent shared conjunct remains unconditional.
                conditional=(semantic_key(node),scope) not in common_atoms
                direct=[(role,ref,None) for role,ref in node.roles if role not in {'kind','value','dimension','axis','relation'} and isinstance(ref,Ref) and ref.sort in {'entity','kind','agent'}]
                for role,value in node.roles:
                    if value not in native_domains or value in bound:continue
                    domain,receipt=native_domains[value]
                    use={'predicate':node.predicate,'role':role,'native_path':[*path,'roles',role],
                         'scope':list(scope)}
                    if use not in receipt['native_uses']:receipt['native_uses'].append(use)
                    direct.extend((role,ref,receipt) for ref,_,_ in domain.candidates)
                obligations=[{**dependency,'unit':unit} for dependency in governors]
                if choice.scope_open:
                    obligations.append({'kind':'meaning','unit':unit,'reason':'unowned_source_scope',
                        'surface':None,'native_path':[],'source_spans':[list(s) for s in choice.deferred],
                        'scope':[],'meaning':encode(choice.node),'lexically_resolved':False})
                if node.predicate.startswith('unresolved'):
                    kind='action' if node.predicate=='unresolved_action' else 'property' if node.predicate=='unresolved_property' else 'meaning'
                    obligations.append({'kind':kind,'surface':roles.get('surface'),'unit':unit,
                        'meaning':encode(node),'scope':list(scope),'native_path':list(path),
                        'reason':roles.get('reason',node.predicate),'lexically_resolved':False})
                for role,value in node.roles:
                    if isinstance(value,Var) and value not in bound:obligations.append({'kind':'role','role':role,'requires':world.seed['frames'].get(node.predicate,{}).get('roles',{}).get(role,value.sort),
                        'unit':unit,'meaning':encode(node),'scope':list(scope),'native_path':[*path,'roles',role],'variable':encode(value)})
                learned=interaction_evidence(world,node) if node.predicate=='unresolved_action' else []
                for role,ref,reference_domain in direct:
                    entry=identity(ref)
                    if entry is None:continue
                    if unit not in entry['source_units']:entry['source_units'].append(unit)
                    origins.setdefault(ref,[unit]);add_dependency(unit,ref,reference_domain)
                    spans=([reference_domain['span']] if reference_domain else
                           [a['span'] for a in addresses if a['role']==role and a.get('reference')==encode(ref)])
                    required=[*obligations,*([{'kind':'identity',**reference_domain}] if reference_domain else [])]
                    item={'unit':unit,'role':role,'predicate':node.predicate,'meaning':encode(node),
                        'root':encode(choice.node),'scope':list(scope),'spans':spans,'native_path':list(path),
                        'dependencies':required,
                        'open':bool(required) or choice.scope_open or conditional,'conditional':conditional or reference_domain is not None,'lexical':choice.lexical,
                        'bindings':[(p,encode(r)) for p,r in choice.bindings]}
                    if reference_domain is not None:
                        item.update(candidate_reference=encode(ref),reference_variable=reference_domain['variable'],
                                    candidate_only=True)
                    if learned:item['interaction_evidence']=learned
                    if item not in entry['roles']:entry['roles'].append(item)
                    for obligation in required:
                        if obligation not in entry['open_dependencies']:entry['open_dependencies'].append(obligation)
        # A constructor failure does not erase already-addressed reference
        # domains. They remain inspectable and askable even when no full root
        # could be retained; no role or identity assignment is fabricated.
        for domain in row.get('graph_diagnostics',{}).get('native_reference_domains',{}).get('domains',()):
            variable=decode(domain['variable'])
            if variable in factored or domain.get('consumed') is False:continue
            factored[variable]={'unit':unit,'surface':domain.get('surface',row.get('text','')[slice(*domain['span'])]),
                'span':domain['span'],'variable':domain['variable'],'expected':domain.get('expected','entity'),
                'candidates':domain['candidates'],'status':'unexpanded','basis':'native_factored_reference',
                'native_root_retained':False,'identity_resolved':False,'joint_assignments_searched':0,
                'joint_satisfiability':'unverified','asserted':False,'native_uses':[]}
        for receipt in factored.values():
            if receipt not in out['reference_domains']:out['reference_domains'].append(receipt)
            for encoded in receipt['candidates']:
                ref=decode(encoded);entry=identity(ref)
                if entry is None:continue
                if unit not in entry['source_units']:entry['source_units'].append(unit)
                mention={'unit':unit,'span':receipt['span'],'mode':'candidate','variable':receipt['variable']}
                if mention not in entry['mentions']:entry['mentions'].append(mention)
                obligation={'kind':'identity',**receipt}
                if obligation not in entry['open_dependencies']:entry['open_dependencies'].append(obligation)
                add_dependency(unit,ref,receipt)
        for surface,refs in sorted(domains.items()):
            receipt={'unit':unit,'surface':surface,'candidates':[encode(r) for r in sorted(refs,key=repr)],
                'status':'ambiguous' if len(refs)>1 else 'source_bound','asserted':False}
            out['reference_domains'].append(receipt)
            if len(refs)>1:
                for ref in refs:
                    entry=identity(ref)
                    if entry is not None:entry['open_dependencies'].append({'kind':'identity',**receipt})
        for domain in situated.get('ambiguous_references',()):
            a,b=domain['span'];candidates=domain['alternatives']
            receipt={'unit':unit,'surface':row.get('text','')[a:b],'span':domain['span'],
                'candidates':candidates,'status':'ambiguous','asserted':False,'basis':'native_role_domain'}
            out['reference_domains'].append(receipt)
            for encoded in candidates:
                entry=identity(decode(encoded))
                if entry is not None:entry['open_dependencies'].append({'kind':'identity',**receipt})
        if out['exhausted']:break
    out['identities']=list(entries.values())
    return out


def situation_expectations(world,groups,rows,*,limit=128):
    """Native state-conditioned hypotheses on exact source-local witnesses.

    Compare literal effects to later observations and use independently
    supported preceding states to activate compatible guarded transitions.
    Prior states are only carried across contiguous state observations; an
    opaque or action-bearing unit breaks that evidence chain. Neither the
    guard nor a matching outcome is proof of lexical meaning or causation.
    """
    from .transitions import state_rows,guard_checks
    out={};checks=0
    def observations(group):
        if not group or any(c.scope_open or c.deferred or not c.lexical or c.occurrence for c in group):return None
        if len({semantic_key(c.node) for c in group})!=1:return None
        n=group[0].node
        if isinstance(n,Form) and n.op not in {'not','and'}:return None
        return state_rows(n)
    # Record nearest prior observations only at open actions. Never carry
    # state through an unmodeled transition or an unresolved source unit.
    prior={};before={}
    for i,g in enumerate(groups):
        if any(isinstance(c.node,Atom) and c.node.predicate=='unresolved_action' for c in g):before[i]=dict(prior)
        states=observations(g)
        if states is None:prior.clear();continue
        for r,d,v in states:
            if r.sort=='entity':prior[(r,d)]=(i,v)
    later={}
    for i in range(len(groups)-1,-1,-1):
        g=groups[i]
        # Independent native providers can retain the same open operation.
        # Count semantic/reference alternatives, not duplicate decoder rows.
        open_actions={(semantic_key(c.node),c.bindings,c.context_paths):c for c in g
                      if isinstance(c.node,Atom) and c.node.predicate=='unresolved_action'}
        for c in open_actions.values():
            if len(open_actions)!=1 or any(x.lexical for x in g):continue
            if c.bindings or c.context_paths:continue
            roles=dict(c.node.roles);surface=roles.pop('surface',None)
            if not isinstance(surface,str) or not any(isinstance(r,Ref) and r.sort=='entity' for r in roles.values()):continue
            previous=before.get(i,{});candidates=[]
            def read(ref,dimension):
                old=previous.get((ref,dimension))
                return [(old[1],f'source-unit:{old[0]}')] if old else []
            for frame,spec in world.seed['frames'].items():
                if checks>=limit:break
                if set(spec['roles'])!=set(roles):continue
                if any(world.compatibility(roles[r],k) is not True for r,k in spec['roles'].items()):continue
                checks+=1;hits=[];conflict=False;changes=[]
                guards=guard_checks(spec,roles,read)
                for role,dim,val in spec.get('effects',()):
                    addr=(roles.get(role),dim)
                    if isinstance(val,dict) or isinstance(val,str) and val.startswith('$'):continue
                    if addr in later:
                        j,observed=later[addr]
                        if val==observed:hits.append({'unit':j,'dimension':dim,'reference':encode(addr[0]),'value':encode(observed)})
                        else:conflict=True
                    if addr in previous:
                        j,observed=previous[addr]
                        if val!=observed:changes.append({'unit':j,'dimension':dim,'reference':encode(addr[0]),'before':encode(observed),'possible_after':encode(val)})
                # A satisfied native guard plus an actual modeled state
                # difference warrants a hypothesis even with no prior verb.
                # It does not imply a desire or that this action occurred.
                prior_fit=bool(guards and all(x['status']=='satisfied' for x in guards) and changes)
                if not (hits or prior_fit) or conflict or any(x['status']=='violated' for x in guards):continue
                if not constraints(world,atom(frame,**roles)):continue
                candidates.append({'frame':frame,'meaning':encode(atom(frame,**roles)),'evidence':hits,
                    'prior_evidence':changes if prior_fit else [],'guard_evidence':guards if prior_fit else [],'lexical_support':False,'asserted':False})
            if candidates:out[i]={'surface':surface,'exhausted':checks>=limit,'alternatives':candidates,
                'prior_only':not any(x['evidence'] for x in candidates),'unknown_alternative':True,'asserted':False,'checks':checks}
        states=observations(g)
        if states is None:
            # Do not use a later state across an intervening unknown action
            # as if it were the immediate result of this one.
            later.clear();continue
        for r,d,v in states:
            if r.sort=='entity':later[(r,d)]=(i,v)
    return out
