"""Recursive, source-relative situation composition over the native meaning algebra.
Only positive root composition licenses child claims. A link is not a causal law.
"""
from .model import Atom, Form, Ref, Var, Number, atom
from .reasoning import semantic_key

LINKS={'because':'cause','means':'method','purpose':'purpose'}
FACTIVE={'and','contrast','after','before'}

def qualified(node, occurrence=False, **attributes):
    return atom('qualified',content=node,occurrence=occurrence,**attributes)

def composite(node):
    return isinstance(node,Atom) and node.predicate=='qualified' or isinstance(node,Form) and (node.op in LINKS or node.op in FACTIVE or node.op=='generic' and (composite(node.args[0]) or isinstance(node.args[0],Form) and node.args[0].op=='while'))

def plan(node, occurrence=False):
    """Compile a recursive tree to ordered claims, qualifiers and directed edges.
    Child indexes preserve occurrence identity, including repeated equal meanings.
    A purpose operand remains a scoped intention, never an actual occurrence.
    """
    from .world import Gap
    leaves=[];edges=[];attrs=[];groups=[]
    def visit(n,occ,depth,generic=False,phase=0):
        if depth>16 or len(leaves)>=32:raise Gap('situation_budget')
        if isinstance(n,Form) and n.op=='generic' and (composite(n.args[0]) or isinstance(n.args[0],Form) and n.args[0].op=='while'):
            return visit(n.args[0],False,depth+1,True,phase)
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if not {'content','occurrence'}<=r.keys() or not r.keys()<={'content','occurrence','time','place'} or type(r['occurrence']) is not bool:raise Gap('invalid_situation_qualifier')
            if 'time' in r and not isinstance(r['time'],(Number,Ref)):raise Gap('invalid_situation_time')
            if 'place' in r and not isinstance(r['place'],Ref):raise Gap('invalid_situation_place')
            i=visit(r['content'],r['occurrence'] and not generic,depth+1,generic,phase)
            attrs.extend((i,k,r[k]) for k in ('time','place') if k in r);return i
        if isinstance(n,Form) and n.op in {'and','contrast'}:
            spans=[];children=[]
            for child in n.args:
                start=len(leaves);children.append(visit(child,occ,depth+1,generic,phase))
                spans.append((start,len(leaves),max(p for _,_,p in leaves[start:])))
            # Independent conjuncts share their final phase. Their textual order
            # alone never resolves contradictory simultaneous observations.
            end=max(p for _,_,p in spans)
            for start,stop,last in spans:
                for index in range(start,stop):
                    node,done,p=leaves[index];leaves[index]=(node,done,p+end-last)
            children=tuple(children)
            key=('group',len(groups));groups.append((key,n,children,generic));return key
        if generic and isinstance(n,Form) and n.op=='while':
            # A generic temporal association describes both situations. It
            # neither executes them nor licenses a cause or necessary rule.
            i=visit(n.args[0],False,depth+1,True,phase)
            j=visit(n.args[1],False,depth+1,True,phase)
            edges.append((j,i,'temporal_context'));return i
        if isinstance(n,Form) and n.op in set(LINKS)|{'after','before'}:
            a,b=n.args
            if n.op=='before':
                i=visit(a,occ,depth+1,generic,phase)
                # The matrix is factual; the subordinate need never occur
                # ("died before receiving help"). Preserve its description.
                j=visit(atom('described',content=b),False,depth+1,generic,phase)
                edges.append((i,j,'before'));return i
            if n.op=='purpose':
                i=visit(a,occ,depth+1,generic,phase)
                # Preserve the entire intended tree, with no projection of its effects.
                j=visit(atom('intended',content=b),False,depth+1,generic,phase)
            else:
                start=len(leaves);j=visit(b,occ,depth+1,generic,phase)
                next_phase=1+max(p for _,_,p in leaves[start:])
                i=visit(a,occ,depth+1,generic,next_phase)
            relation='before' if n.op=='after' else 'causal_type' if generic and n.op=='because' else LINKS[n.op]
            edges.append((j,i,relation));return i
        i=len(leaves);leaves.append((Form('generic',(n,)) if generic else n,occ and not generic,phase));return i
    focus=visit(node,occurrence,0)
    return leaves,edges,attrs,focus,groups

def grounded_subtrees(node, occurrence=False):
    """Maximal independently assertable subtrees of an incomplete meaning.
    Never promote operands of nonasserting scopes or discard an intact link.
    Qualification carrying unknown attachment scope remains unresolved.
    """
    from .language import unresolved
    if not unresolved(node):return [(node,occurrence)]
    if isinstance(node,Atom) and node.predicate=='definition':
        # An open definition is itself an admissible description. Its
        # unresolved descendants never become asserted occurrences.
        return [(node,False)]
    if isinstance(node,Atom) and node.predicate=='qualified':
        r=dict(node.roles)
        if set(r)=={'content','occurrence'}:return grounded_subtrees(r['content'],r['occurrence'])
    if isinstance(node,Form):
        if node.op=='request' and isinstance(node.args[0],Form) and node.args[0].op in {'purpose','until'}:
            main=node.args[0].args[0]
            return [(Form('request',(main,)),False)] if not unresolved(main) else []
        if node.op in {'and','contrast','because','means','after'}:
            children=node.args if node.op in {'and','contrast'} else tuple(reversed(node.args))
            return [part for child in children for part in grounded_subtrees(child,occurrence)]
        if node.op in {'purpose','before'}:return grounded_subtrees(node.args[0],occurrence)
    return []


def scoped_projections(node):
    """Keep force while selecting a directive's independently requested act."""
    if isinstance(node,Form) and node.op=='request' and isinstance(node.args[0],Form) and node.args[0].op in {'purpose','until'}:
        return [Form('request',(node.args[0].args[0],))]
    return []

def positive_link_components(node):
    """Retain whole asserted situation links beneath adapter qualification.

    Traverse only positive conjunction and an exact non-occurrence qualifier.
    Never project a link's children, a state, or content beneath a modal,
    negation, report, function, quantifier or occurrence qualifier. This keeps
    a whole purpose query equivalent with or without a sibling analogy while
    preventing old state conjunctions from reviving superseded observations.
    """
    if isinstance(node,Atom) and node.predicate=='qualified':
        roles=dict(node.roles)
        if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            yield from positive_link_components(roles['content'])
    elif isinstance(node,Form) and node.op=='and':
        for child in node.args:yield from positive_link_components(child)
    elif isinstance(node,Form) and node.op in LINKS:
        yield node

def check_compositions(world,at):
    """Check source tree/leaf correspondence, ownership, order and qualifiers."""
    from .world import Gap
    seen=set();positions={r:i for i,r in enumerate(world.claims)}
    for root,children in world.compositions.items():
        t=world.traces[root]
        if t.step>at:continue
        node,occ=world.claims[root];leaves,_,_,_,_=plan(node,occ)
        if not composite(node) or len(children)!=len(leaves) or root in children or len(set(children))!=len(children):return False
        if seen.intersection(children) or any(x not in positions for x in children):return False
        scheduled=[children[index] for index,_ in sorted(enumerate(leaves),key=lambda row:row[1][2])]
        if sorted(children,key=positions.get)!=scheduled:return False
        for child,(n,o,phase) in zip(children,leaves):
            if child not in world.claims or world.claims[child]!=(n,o):return False
            c=world.traces[child]
            if (c.input_id,c.step,c.text,c.rule)!=(t.input_id,t.step,t.text,'source_meaning'):return False
            if c.phase!=t.phase+phase:return False
            if positions[child]<=positions[root]:return False
        seen.update(children)
    return all(not composite(n) or root in world.compositions for root,(n,_) in world.claims.items() if world.traces[root].step<=at)

def source_only_steps(world):
    """Conceptual evidence is not an interruption of the situated discourse.

    Require source receipts, not a lexical cue; any situated claim, effect,
    occurrence or unaccounted gap prevents a step from being transparent.
    """
    steps={t.step for t in world.traces.values() if 'source_only_learning' in t.interpretation and t.rule in {'source_meaning','retained_meaning'}}
    if not steps:return steps
    steps-={e.step for e in world.events}
    steps-={world.traces[e.introduction].step for e in world.entities.values()}
    steps-={step for rows in (*world.history.values(),*world.invalidations.values()) for step,*_ in rows}
    steps-={world.traces[t].step for t in world.claims if 'source_only_learning' not in world.traces[t].interpretation}
    steps-={g['step'] for g in world.gaps if 'source_only_learning' not in getattr(world.traces.get(g['detail'].get('retained_trace')),'interpretation',())}
    return steps


def situated_antecedent_step(world, step):
    """Find the last discourse input at or before step, across document admissions."""
    documents = source_only_steps(world)
    while step in documents:
        step -= 1
    return step


def recovered_situations(world,at,recovered=None):
    """The existing native recovery projection supplies stable situation roots.

    A recovered description has an original identity but becomes available only
    when all resolving evidence exists. No occurrence, state write, or scoped
    child is promoted. The same rows are used by decoding and proof projection.
    """
    from .concepts import recovered_bindings
    for tr,node,leaves,deps in recovered_bindings(world,at) if recovered is None else recovered:
        if world.traces[tr].rule=='retained_binding' and leaves and leaves[0]==node:
            yield tr,node,deps,max(world.traces[d].step for d in deps)


def open_situation(world,trace,at):
    """A source-local identity, not an assertion of its unresolved content.

    Only an exact finite descriptive root with a shared native category is
    licensed here. Questions, occurrences, scoped/nonprojectable alternatives
    and different root categories are not interchangeable situation identities.
    """
    from .concepts import binding_alternatives
    from .grounding import digest
    t=world.traces.get(trace)
    if not t or t.rule!='retained_binding' or t.step!=at-1:return None
    gaps=[g for g in world.gaps if g['step']==t.step]
    if len(gaps)!=1:return None
    g=gaps[0];d=g['detail']
    if (d.get('retained_trace')!=trace or d.get('native_root') is not True
            or g['input']!=t.input_id or g['text']!=t.text
            or 'binding_frontier:'+digest({k:v for k,v in d.items() if k!='retained_trace'}) not in t.interpretation):return None
    nodes=binding_alternatives(world,d,t.step)
    if not nodes or not all(r['projectable'] for r in d.get('source_roots',())):return None
    categories={world.seed.get('situation_categories',{}).get(n.predicate) if isinstance(n,Atom) else None for n in nodes}
    return next(iter(categories)) if len(categories)==1 and None not in categories else None


def designation_candidates(world,label):
    """Immediate, positively introduced situation candidates; native category
    constraints narrow explicit demonstrative naming, not recency alone.
    A label is a name, not a global synonym for its head or the whole event.
    """
    from .nominals import shape
    head=label.casefold()
    if head not in world.seed['kinds']:
        spec=shape(world.seed,head)
        if spec:head=spec['head']
    kind=Ref(head,'kind')
    # A known process/event head provides a semantic type constraint. An
    # unknown arbitrary label cannot distinguish a thing from its situation.
    if not any(world.compatibility(kind,k) is True for k in ('process','event')):return []
    step = situated_antecedent_step(world, world.step-1)
    gaps = [g for g in world.gaps if g['step']==step]
    if gaps:
        rows = []
        for gap in gaps:
            trace = gap['detail'].get('retained_trace')
            category = open_situation(world, trace, step+1)
            if category and world.compatibility(kind,category) is True:
                rows.append((Ref(trace,'situation'),trace))
        return rows
    return [(ref,tr) for tr,node,ref,category,_ in discourse_antecedents(world, step, at=world.step-1)
            if category and world.compatibility(kind,category) is True]


def discourse_antecedents(world, step, *, at=None, include_partial=False):
    """Source-local referents and the evidence available at the requested step."""
    from .relational import description_report
    from .language import unresolved
    from .reasoning import free_vars
    if not include_partial:
        # A name can follow the original mention or the evidence that settled it.
        # Reconsidering an earlier name uses only evidence alive at query time.
        for trace,node,deps,ready in recovered_situations(world, step if at is None else at):
            if isinstance(node,Atom) and step in (world.traces[trace].step, ready):
                category = world.seed.get('situation_categories', {}).get(node.predicate)
                yield trace, node, Ref(trace,'situation'), category, deps
    if not include_partial and any(g['step']==step and g['reason']!='unknown_effect_outcome' for g in world.gaps):
        return
    for trace,(node,_) in world.claims.items():
        t=world.traces[trace]
        if t.step!=step or t.rule!='source_meaning' or trace in world.compositions:continue
        if unresolved(node) or free_vars(node) or description_report(world,node,step)[0] is not True:continue
        if isinstance(node,Form) and node.op=='generic':node=node.args[0]
        if isinstance(node,Form) and node.op=='not' and isinstance(node.args[0],Atom):
            yield trace,node.args[0],None,None,(trace,)
            continue
        if not isinstance(node,Atom):continue
        category=world.seed.get('situation_categories',{}).get(node.predicate)
        if node.predicate=='happen':
            subject=dict(node.roles).get('subject')
            if isinstance(subject,Ref) and subject.sort=='kind':category=subject.name
        # Neither a known child of a named conditional nor a hypothetical
        # assertion is an actual occurrence. Preserve the projected identity.
        event=next((e for e in world.events if e.trace==trace),None)
        sid=event.id if event else Ref(trace,'situation')
        yield trace, node, sid, category, (trace,)


def source_evidence(world,trace,at):
    """Return the original or currently recovered meaning and its proof dependencies."""
    owner = world.traces.get(trace)
    if owner is None or owner.step > at:
        return None
    if owner.rule == 'source_meaning' and trace in world.claims and trace not in world.compositions:
        return world.claims[trace][0], (trace,)
    if owner.rule == 'retained_binding':
        return next(((node,deps) for tr,node,deps,_ in recovered_situations(world,at) if tr==trace), None)
    return None


def situation_evidence(world,ref,at=None):
    """Evidence for a named situation as it stood before the reference."""
    at=world.step if at is None else at
    if not isinstance(ref,Ref):return None
    if ref.sort=='event':
        trace=next((e.trace for e in world.events if e.id==ref and e.step<at),None)
    elif ref.sort=='situation':
        trace=ref.name
        if any(e.trace==trace and e.step<at for e in world.events):return None
    else:return None
    return source_evidence(world, trace, at-1)


def situation_source(world,ref,at=None):
    at = world.step if at is None else at
    if isinstance(ref,Ref) and ref.sort=='situation':
        step = situated_antecedent_step(world, at-1)
        if open_situation(world,ref.name,step+1):
            return ref.name
    evidence = situation_evidence(world,ref,at)
    return evidence[1][0] if evidence else None

def projection(world,at,recovered=None):
    """Derive situation identity and relationships from validated claims.
    Occurrences use existing event IDs; state/proposition claims use trace IDs.
    No separate fact store or special question evaluator.
    """
    events={e.trace:e for e in world.events if e.step<=at}
    ids={};out=[]
    current_traces={tr for ref,slot in world.history for _,tr in world.values(ref,slot,at)}
    for tr,(node,occ) in world.claims.items():
        t=world.traces[tr]
        if t.step>at or t.rule!='source_meaning' or tr in world.compositions:continue
        e=events.get(tr);sid=e.id if e else Ref(tr,'situation');mode='occurrence' if e else 'assertion'
        if isinstance(node,Form) and node.op=='generic':node=node.args[0];mode='generic'
        if isinstance(node,Atom) and node.predicate in {'intended','described'}:
            mode=node.predicate;node=dict(node.roles)['content']
            if isinstance(node,Atom) and node.predicate=='qualified':node=dict(node.roles)['content']
        ids[tr]=sid
        out.append((atom('situation',id=sid,content=node,mode=mode),(tr,),'situation_identity'))
        if mode=='assertion' and tr in current_traces:
            out.append((atom('current_situation',id=sid),(tr,),'current_state_identity'))
        if e and e.elapsed_seconds is not None and e.delay_seconds is not None:
            prior=[p for p in world.events if p.step<=e.step and p.id!=e.id and p.step<e.step]
            if prior:out.append((atom('qualifier',id=sid,kind='time',value=Number(e.elapsed_seconds,'s')),(tr,prior[-1].trace),'event_clock'))
    for root,children in world.compositions.items():
        if world.traces[root].step>at:continue
        leaves,edges,attrs,_,groups=plan(*world.claims[root])
        local={i:(ids[tr],(tr,)) for i,tr in enumerate(children)}
        def content(n):
            if isinstance(n,Atom) and n.predicate=='qualified':return content(dict(n.roles)['content'])
            if isinstance(n,Form) and n.op in {'and','contrast'}:return Form(n.op,tuple(content(x) for x in n.args))
            return n
        for key,node,members,generic in groups:
            sid=Ref(root+':group:'+str(key[1]),'situation')
            deps=tuple(dict.fromkeys(d for m in members for d in local[m][1]));local[key]=(sid,deps)
            out.append((atom('situation',id=sid,content=content(node),mode='generic' if generic else 'assertion'),(root,)+deps,'composite_situation'))
            for member in members:
                target,d=local[member];out.append((atom('situation_member',group=sid,member=target),(root,)+d,'situation_membership'))
        for a,b,kind in edges:
            x,xd=local[a];y,yd=local[b];deps=tuple(dict.fromkeys((root,)+xd+yd))
            out.append((atom('situation_link',source=x,target=y,kind=kind,facet='when' if kind in {'before','temporal_context'} else 'how' if kind=='method' else 'why'),deps,'explicit_situation_link'))
        for i,k,v in attrs:
            x,xd=local[i];out.append((atom('qualifier',id=x,kind=k,value=v),(root,)+xd,'explicit_situation_qualifier'))
    for tr,node,deps,_ in recovered_situations(world,at,recovered):
        out.append((atom('situation',id=Ref(tr,'situation'),content=node,mode='assertion'),deps,'recovered_situation_identity'))
    # Describe fixed roles of existential actions without exposing witnesses.
    # Only produce this view for frames that have a closed quantified situation;
    # ordinary source graphs retain their existing lightweight projections.
    from .reasoning import free_vars
    from .grounding import constraints
    scoped=[];plain=[]
    for node,deps,_ in tuple(out):
        if not isinstance(node,Atom) or node.predicate!='situation':continue
        row=dict(node.roles);body=row['content'];bound=set()
        while isinstance(body,Form) and body.op=='exists':
            if body.var in bound or not isinstance(body.domain,Ref) or body.domain.sort!='kind':break
            bound.add(body.var);body=body.args[0]
        if (not isinstance(body,Atom) or body.predicate not in world.seed['frames']
                or not free_vars(body)<=bound or not constraints(world,row['content'])):continue
        if bound and row['mode']=='occurrence':continue
        (scoped if bound else plain).append((row,body,deps))
    frames={body.predicate for _,body,_ in scoped}
    for row,body,deps in scoped+[r for r in plain if r[1].predicate in frames]:
        out.append((atom('situation_frame',id=row['id'],frame=Ref(body.predicate,'action'),mode=row['mode']),deps,'descriptive_frame_view'))
        for role,value in body.roles:
            if not free_vars(value):out.append((atom('situation_role',id=row['id'],role=role,value=value),deps,'fixed_descriptive_role'))
    # A stated value for a causal description uses the same generic causal
    # graph as a because-clause. Neither factor nor effect is an occurrence.
    from .relational import contract,description_report
    for tr,(node,_) in world.claims.items():
        if world.traces[tr].step>at or not isinstance(node,Atom):continue
        spec=contract(world,node) or {};roles=dict(node.roles)
        if not spec.get('causal_value_role'):continue
        slot=roles.get('subject');slot_spec=contract(world,slot) or {}
        effect_role=slot_spec.get('causal_effect_role')
        if not effect_role:continue
        grounded,proof,_=description_report(world,node,at)
        if grounded is not True:continue
        dependencies=tuple(dict.fromkeys((tr,)+proof))
        effect=dict(slot.roles)[effect_role];value=roles[spec['causal_value_role']]
        source=Ref(tr+':factor','situation');target=Ref(tr+':effect','situation')
        out.extend([
            (atom('situation',id=source,content=atom('factor',content=value),mode='generic'),dependencies,'descriptive_causal_factor'),
            (atom('situation',id=target,content=atom('happen',subject=effect),mode='generic'),dependencies,'descriptive_causal_effect'),
            (atom('situation_link',source=source,target=target,kind='causal_type',facet='why'),dependencies,'descriptive_causal_link')])
    # Executed effects link to the exact causal occurrence/claim and its state
    # proof (including all atomic transition preconditions).
    for (ref,slot),rows in world.history.items():
        for value,tr in world.values(ref,slot,at):
            t=world.traces[tr]
            if not t.rule.startswith('frame_effect:') or not t.dependencies:continue
            cause=t.dependencies[0]
            if cause not in ids:continue
            if slot=='location':content=atom('in',subject=ref,object=value)
            elif slot=='owner':content=atom('owner',subject=ref,object=value)
            else:
                content=atom('state',subject=ref,dimension=slot,value=True if type(value) is bool else value)
                if value is False:content=Form('not',(content,))
            sid=Ref(tr,'situation')
            out.append((atom('situation',id=sid,content=content,mode='assertion'),(tr,),'effect_situation'))
            out.append((atom('current_situation',id=sid),(tr,),'current_state_identity'))
            out.append((atom('situation_link',source=ids[cause],target=sid,kind='effect',facet='why'),(tr,cause),'computed_causal_effect'))
            out.append((atom('situation_link',source=ids[cause],target=sid,kind='effect',facet='how'),(tr,cause),'computed_causal_effect'))
    return out


def selection(content, question, *, mode=None,current=False,relation=None):
    """All question forms are native graph joins; answer variables are explicit."""
    id=Var('@situation','any');m=mode or Var('@mode','text')
    root=atom('situation',id=id,content=content,mode=m)
    if question in {'who','what'}:return root
    if question in {'when','where'}:
        return Form('and',(root,atom('qualifier',id=id,kind='time' if question=='when' else 'place',value=Var('answer','any'))))
    other=Var('@related','any');kind=relation or Var('relation','text')
    parts=[root,atom('situation_link',source=other,target=id,kind=kind,facet=question),atom('situation',id=other,content=Var('answer','meaning'),mode=Var('@related_mode','text'))]
    signed=content.args[0] if isinstance(content,Form) and content.op=='not' else content
    if current and isinstance(signed,Atom) and signed.predicate in {'state','in','owner'}:
        parts.append(atom('current_situation',id=id))
    return Form('and',tuple(parts))


def facet_role_queries(world, query):
    """Interpret a missing situation qualifier as a declared native role.

    The facet remains separate from arrival, location, or event occurrence.
    This only offers a present conceptual-description reading. A question
    about a specific event must retain its actual event identity and scope.
    """
    if world.chronological or not isinstance(query,Form) or query.op!='and' or len(query.args)!=2:return
    root,qualifier=query.args
    if not isinstance(root,Atom) or root.predicate!='situation' or not isinstance(qualifier,Atom) or qualifier.predicate!='qualifier':return
    r=dict(root.roles);q=dict(qualifier.roles);content=r.get('content')
    if not isinstance(r.get('mode'),Var) or not isinstance(r.get('id'),Var) or q.get('id')!=r['id'] or not isinstance(q.get('value'),Var) or not isinstance(content,Atom):return
    roles=dict(content.roles);owner=roles.get('subject')
    if not isinstance(owner,Ref) or owner.sort!='kind':return
    spec=world.seed['frames'].get(content.predicate,{})
    for role in spec.get('selection_facets',{}).get(q.get('kind'),()):
        if role in roles:continue
        yield role,atom(content.predicate,**{**roles,role:q['value']})


def fixed_role_query(world, query):
    """A present descriptive selection may omit unrequested arguments.

    Keep situation identity, mode and all requested/explicit roles. Only
    variables inserted by the adapter for missing arguments may be omitted;
    an unknown witness cannot become an answer or an invented category.
    """
    if world.chronological:return None
    parts=list(query.args) if isinstance(query,Form) and query.op=='and' else [query]
    changed=False;out=[]
    for part in parts:
        if not isinstance(part,Atom) or part.predicate!='situation':out.append(part);continue
        row=dict(part.roles);body=row.get('content')
        if (not isinstance(body,Atom) or body.predicate not in world.seed['frames'] or not isinstance(row.get('mode'),Var)):
            out.append(part);continue
        roles=dict(body.roles);spec=world.seed['frames'][body.predicate]
        owner=roles.get(spec.get('surface_subject','subject'))
        omitted={k for k,v in roles.items() if isinstance(v,Var) and v.name=='@missing:'+k}
        if not omitted or not isinstance(owner,Ref) or owner.sort!='kind':out.append(part);continue
        # Do not remove an omitted variable that is shared elsewhere.
        from .reasoning import free_vars
        if any(roles[k] in free_vars(other) for k in omitted for other in parts if other is not part):out.append(part);continue
        out.append(atom('situation_frame',id=row['id'],frame=Ref(body.predicate,'action'),mode=row['mode']))
        out.extend(atom('situation_role',id=row['id'],role=k,value=v) for k,v in roles.items() if k not in omitted)
        changed=True
    return Form('and',tuple(out)) if changed else None
