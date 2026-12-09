"""Recursive, source-relative situation composition over the native meaning algebra.
Only positive root composition licenses child claims. A link is not a causal law.
"""
from .model import Atom, Form, Ref, Var, Number, atom, encode
from .reasoning import semantic_key

LINKS={'because':'cause','means':'method','purpose':'purpose'}
FACTIVE={'and','contrast','after','before'}

def context_owner_root(record):
    """A replayed opener keeps its ordinary native owner as scope identity."""
    return record.get('context_owner',record['root'])

def qualified(node, occurrence=False, **attributes):
    return atom('qualified',content=node,occurrence=occurrence,**attributes)

def composite(node):
    return isinstance(node,Atom) and node.predicate=='qualified' or isinstance(node,Form) and (node.op in LINKS or node.op in FACTIVE or node.op=='generic' and (composite(node.args[0]) or isinstance(node.args[0],Form) and node.args[0].op=='while'))

def plan(node, occurrence=False, *, owned=False):
    """Compile a recursive tree to ordered claims, qualifiers and directed edges.
    Child indexes preserve occurrence identity, including repeated equal meanings.
    A purpose operand remains a scoped intention, never an actual occurrence.
    """
    from .world import Gap
    leaves=[];edges=[];attrs=[];groups=[];addresses={};edge_paths=[];attr_paths=[]
    def visit(n,occ,depth,generic=False,phase=0,address=()):
        if depth>16 or len(leaves)>=32:raise Gap('situation_budget')
        if isinstance(n,Form) and n.op=='generic' and (composite(n.args[0]) or isinstance(n.args[0],Form) and n.args[0].op=='while'):
            return visit(n.args[0],False,depth+1,True,phase,(*address,0))
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if not {'content','occurrence'}<=r.keys() or not r.keys()<={'content','occurrence','time','place'} or type(r['occurrence']) is not bool:raise Gap('invalid_situation_qualifier')
            if 'time' in r and not isinstance(r['time'],(Number,Ref)):raise Gap('invalid_situation_time')
            if 'place' in r and not isinstance(r['place'],Ref):raise Gap('invalid_situation_place')
            i=visit(r['content'],r['occurrence'] and not generic,depth+1,generic,phase,(*address,'content'))
            for k in ('time','place'):
                if k in r:attrs.append((i,k,r[k]));attr_paths.append((*address,k))
            return i
        if isinstance(n,Form) and n.op in {'and','contrast'}:
            spans=[];children=[]
            for index,child in enumerate(n.args):
                start=len(leaves);children.append(visit(child,occ,depth+1,generic,phase,(*address,index)))
                spans.append((start,len(leaves),max(p for _,_,p in leaves[start:])))
            # Independent conjuncts share their final phase. Their textual order
            # alone never resolves contradictory simultaneous observations.
            end=max(p for _,_,p in spans)
            for start,stop,last in spans:
                for index in range(start,stop):
                    node,done,p=leaves[index];leaves[index]=(node,done,p+end-last)
            children=tuple(children)
            key=('group',len(groups));groups.append((key,n,children,generic));addresses[key]=address;return key
        if generic and isinstance(n,Form) and n.op=='while':
            # A generic temporal association describes both situations. It
            # neither executes them nor licenses a cause or necessary rule.
            i=visit(n.args[0],False,depth+1,True,phase,(*address,0))
            j=visit(n.args[1],False,depth+1,True,phase,(*address,1))
            edges.append((j,i,'temporal_context'));edge_paths.append(address);return i
        if isinstance(n,Form) and n.op in set(LINKS)|{'after','before'}:
            a,b=n.args
            if n.op=='before':
                i=visit(a,occ,depth+1,generic,phase,(*address,0))
                # The matrix is factual; the subordinate need never occur
                # ("died before receiving help"). Preserve its description.
                j=visit(atom('described',content=b),False,depth+1,generic,phase,(*address,1))
                edges.append((i,j,'before'));edge_paths.append(address);return i
            if n.op=='purpose':
                i=visit(a,occ,depth+1,generic,phase,(*address,0))
                # Preserve the entire intended tree, with no projection of its effects.
                j=visit(atom('intended',content=b),False,depth+1,generic,phase,(*address,1))
            else:
                start=len(leaves);j=visit(b,occ,depth+1,generic,phase,(*address,1))
                next_phase=1+max(p for _,_,p in leaves[start:])
                i=visit(a,occ,depth+1,generic,next_phase,(*address,0))
            relation='before' if n.op=='after' else 'causal_type' if generic and n.op=='because' else LINKS[n.op]
            edges.append((j,i,relation));edge_paths.append(address);return i
        i=len(leaves);leaves.append((Form('generic',(n,)) if generic else n,occ and not generic,phase));addresses[i]=address;return i
    focus=visit(node,occurrence,0)
    result=(leaves,edges,attrs,focus,groups)
    return (*result,(addresses,edge_paths,attr_paths)) if owned else result

# Meaning-valued attitude predicates retain their own force. Partial content
# is never evidence for its naked proposition or an actual world transition.
CONTENT_ATTITUDES={'say','report','think','believe','notice'}


def scoped_content_parts(node):
    """Project a positive nominal fact within the same attributed attitude.

    Only a conjunctive operand with explicitly local attachment gaps licenses
    this projection. No extraction through a negation, alternative, condition,
    causal link, quantifier or arbitrary unresolved predicate.
    """
    from .language import unresolved
    def flatten(n):
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return flatten(r['content'])
        if isinstance(n,Form) and n.op=='and':return [p for c in n.args for p in flatten(c)]
        return [n]
    if isinstance(node,Form) and node.op in {'past','perfect'}:
        return [Form(node.op,(n,)) for n in scoped_content_parts(node.args[0])]
    if not isinstance(node,Atom) or node.predicate not in CONTENT_ATTITUDES:return []
    r=dict(node.roles)
    if set(r)!={'subject','content'}:return []
    content=r['content'];parts=flatten(content);gaps=list(positive_open_attachments(content))
    if not gaps or any(unresolved(p) and p not in gaps for p in parts):return []
    return [atom(node.predicate,subject=r['subject'],content=p) for p in parts
            if isinstance(p,Atom) and p.predicate in {'isa','has','count','count_bound'} and not unresolved(p)]


def common_projections(nodes):
    """Structural agreement across explicitly supplied alternatives.

    A non-occurrence qualifier with no extra attributes is transparent at
    positive Boolean boundaries. Scope-bearing operands remain indivisible.
    No single alternative's witnesses or events are promoted.
    """
    from .language import unresolved
    from .grounding import atoms
    from .reasoning import boolean_parts, WorkLimit, free_vars
    def bare(n):
        if isinstance(n,Atom) and n.predicate=='qualified':
            r=dict(n.roles)
            if set(r)=={'content','occurrence'} and r['occurrence'] is False:return bare(r['content'])
        if isinstance(n,Form) and n.op in {'and','or'}:return Form(n.op,tuple(bare(c) for c in n.args))
        return n
    try:
        if len(nodes)<2:return []
        common=boolean_parts(bare(nodes[0]))
        for n in nodes[1:]:
            other=boolean_parts(bare(n));common={k:v for k,v in common.items() if k in other}
    except WorkLimit:return []
    return [p for p in common.values() if not unresolved(p) and not free_vars(p)
            and not (isinstance(p,Form) and p.op=='and')
            and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(p))]


def descriptive_addresses(node, address=(), *, links=False, event_scope=False):
    """Exact native role/argument paths through positive descriptive scope.

    An address identifies an occurrence, not merely an equal semantic value.
    A modifier, quantified body, attitude, disjunction, or occurrence cannot
    be projected as an independent positive operand by this traversal.
    ``event_scope`` opts in to the past/voice envelopes that still describe
    their content. Callers that key observations or claims by exact form keep
    the envelope by default.
    """
    if isinstance(node, Atom) and node.predicate == 'qualified':
        r=dict(node.roles)
        if set(r)=={'content','occurrence'} and r['occurrence'] is False:
            yield from descriptive_addresses(r['content'], (*address,'content'),links=links,event_scope=event_scope)
            return
    if event_scope and isinstance(node, Atom) and node.predicate == 'unresolved_fragment':
        r=dict(node.roles)
        if r.get('reason') == 'event_voice_open' and isinstance(r.get('content'), (Atom, Form)):
            yield from descriptive_addresses(r['content'], (*address,'content'),links=links,event_scope=event_scope)
            return
    if isinstance(node, Form):
        if event_scope and node.op == 'past' and len(node.args) == 1 and node.var is None:
            yield from descriptive_addresses(node.args[0], (*address,0),links=links,event_scope=event_scope)
            return
        if node.op in {'and','contrast'} or links and node.op in {'because','means','after'}:
            for i,child in enumerate(node.args):
                yield from descriptive_addresses(child, (*address,i),links=links,event_scope=event_scope)
            return
        if links and node.op in {'purpose','before'}:
            yield from descriptive_addresses(node.args[0], (*address,0),links=links,event_scope=event_scope)
            return
    yield address,node


def descriptive_components(node, *, links=False):
    """Positive description projection using the same native scope traversal.

    With links=True follow existing factive directions, never nonfactive
    subordinate content. This is descriptive evidence, not event execution.
    """
    for _,part in descriptive_addresses(node,links=links):yield part


def grounded_subtrees(node, occurrence=False):
    """Maximal independently assertable subtrees of an incomplete meaning.
    Never promote operands of nonasserting scopes or discard an intact link.
    Qualification carrying unknown attachment scope remains unresolved.
    """
    from .language import unresolved
    if not unresolved(node):return [(node,occurrence)]
    scoped=scoped_content_parts(node)
    if scoped:return [(Form('past',(n,)) if occurrence else n,False) for n in scoped]
    if isinstance(node,Atom) and node.predicate=='definition':
        # An open definition is itself an admissible description. Its
        # unresolved descendants never become asserted occurrences.
        return [(node,False)]
    if isinstance(node,Atom) and node.predicate=='qualified':
        r=dict(node.roles)
        if set(r)=={'content','occurrence'}:return grounded_subtrees(r['content'],r['occurrence'])
    if isinstance(node,Form):
        if node.op=='past':
            # Independently understood conjuncts remain historical. A past
            # source can supply past(P), never a present-state assignment.
            return [(Form('past',(part,)),False)
                    for part,_ in grounded_subtrees(node.args[0],False)]
        if node.op=='request' and isinstance(node.args[0],Form) and node.args[0].op in {'purpose','until'}:
            main=node.args[0].args[0]
            return [(Form('request',(main,)),False)] if not unresolved(main) else []
        if node.op in {'and','contrast','because','means','after'}:
            children=node.args if node.op in {'and','contrast'} else tuple(reversed(node.args))
            return [part for child in children for part in grounded_subtrees(child,occurrence)]
        if node.op in {'purpose','before'}:return grounded_subtrees(node.args[0],occurrence)
        if node.op=='or' and not occurrence:return [(p,False) for p in common_projections(node.args)]
    return []



def _open_conditional_ownership(world,node,text):
    """Keep failed consequent ownership local when lexical meaning closes.

    An explicit construction receipt can distinguish a fresh result from an
    equal kind-valued guard participant. Learning the predicate cannot erase
    that unresolved identity. Preserve every outer operator and the original
    result as content; the receipt does not choose an existential reading.
    """
    import json
    from .grounding import digest,atoms
    from .concepts import conditional_result_ownership
    interpretation=world.interpretation_refs;receipts=set()
    for marker in interpretation:
        if not isinstance(marker,str) or not marker.startswith('conditional_operands:'):continue
        try:root,_=json.loads(marker[len('conditional_operands:'):])
        except (ValueError,TypeError):continue
        if isinstance(root,str):receipts.add(root)
    if not receipts:return node
    def visit(value):
        if isinstance(value,Atom):
            fields={role:visit(child) for role,child in value.roles}
            return value if fields==dict(value.roles) else atom(value.predicate,**fields)
        if not isinstance(value,Form):return value
        pending=(value.op=='if' and len(value.args)==2
                 and any(a.predicate in {'state','unresolved_property'} for a in atoms(value.args[0]))
                 and digest(world.normalize(value)) in receipts
                 and conditional_result_ownership(world,*value.args,interpretation,provisional=True) is None)
        args=tuple(visit(child) for child in value.args);domain=visit(value.domain)
        if pending:
            args=(args[0],atom('unresolved_fragment',reason='conditional_result_ownership_open',surface=text,content=args[1]))
        return value if args==value.args and domain==value.domain else Form(value.op,args,value.var,domain)
    return visit(node)


def admit_source_meaning(world,node,text,prior_entities,occurrence=False):
    """One source-to-world projection gate for requests and statements.

    An incomplete root remains the owner of its open operands. Its positive
    projection is admitted through exactly the same native gate as a complete
    root; no source-language token participates in the projection decision.
    """
    from .language import unresolved
    active=getattr(world,'active_reading',False) and not world.chronological
    if active:
        from .composition import controlled_subject
        node=_open_conditional_ownership(world,node,text)
        # Reference alternatives are interpretations of a source, not an
        # explicit author assertion of a logical disjunction. Retain that
        # distinction and leave the original source available for refinement.
        if isinstance(node,Form) and node.op=='or' and any(
                d.get('kind')=='reference'
                for d in world.active_decisions.get(world.input_id,())):
            node=atom('unresolved_fragment',surface=text,reason='reference_alternatives_open',content=node)
        reference_decisions=[d for d in world.active_decisions.get(world.input_id,())
                             if d.get('kind')=='concept_reference' and d.get('reference_open')]
        own_context=(isinstance(node,Atom) and node.predicate=='unresolved_fragment'
                     and dict(node.roles).get('reason')=='descriptive_context_open')
        if reference_decisions and not occurrence and not own_context:
            # A preferred conceptual identity is available to native queries,
            # but cannot become a direct teaching assertion or observation.
            fields={'surface':text,'reason':'concept_reference_open','content':node}
            owner=controlled_subject(node,outer=True)
            if owner is not None:fields['subject']=owner
            node=atom('unresolved_fragment',**fields)
        # An unresolved contextual envelope is not an unconditional world.
        # Carry it forward in this reading episode until another explicit
        # contextual envelope replaces it. Its contents remain locally usable.
        context=getattr(world,'active_open_context',None)
        dependencies=()
        if context and not own_context:
            fields={'surface':text,'start':Number(0),'end':Number(len(text)),
                    'reason':'descriptive_context_open','context':context['context'],
                    'content':node,'context_source':context['source']}
            owner=controlled_subject(node,outer=True)
            if owner is not None:fields['subject']=owner
            node=atom('unresolved_fragment',**fields)
            if context.get('trace') in world.traces:
                dependencies=tuple(dict.fromkeys((*dependencies,context['trace'])))
        if own_context:
            node=atom(node.predicate,**{**dict(node.roles),'context_source':world.input_id})
        trace=world.trace(text,'active_source_root',dependencies)
        if own_context:
            world.active_open_context={'context':dict(node.roles)['context'],
                                       'source':world.input_id,'trace':trace}
        record={'root':node,'occurrence':occurrence,'source':text,'trace':trace}
        if context and not own_context and 'owner_root' in context:
            record['context_requirement']={'source':context['source'],'root':context['owner_root']}
        opener=getattr(world,'reading_context_opener',None)
        if own_context and opener and opener[0]==world.input_id:
            # The ordinary decode was checked before this lexical trial.
            # Only its body may change; the original owner is not redefined
            # by the lesson whose application it authorizes.
            original=opener[1]
            if {k:v for k,v in node.roles if k!='content'}=={k:v for k,v in original.roles if k!='content'}:
                record['context_owner']=original
        world.active_roots[world.input_id]=record
        attention=getattr(world,'active_attention',None)
        if attention is not None and not occurrence:
            attention.register_references(world,world.input_id,node,trace)
        if attention is not None and not occurrence:
            attention.register_actions(world,world.input_id,node,trace)
    if not unresolved(node):
        world.admit(node,text,occurrence=occurrence)
        return
    from .grounding import atoms
    known=grounded_subtrees(node,occurrence)
    if active and not occurrence:
        # Explicitly retained local interpretations can compute on the preferred
        # world even when their parent source remains open. Only positive native
        # occurrence addresses are traversed; no unwrapping quote, modal,
        # disjunction, negation, binder, or opaque predicate content.
        attention=getattr(world,'active_attention',None)
        if attention is not None:
            attention.register_nominals(world,world.input_id,node,trace)
            for address,fragment in descriptive_addresses(node):
                if isinstance(fragment,Atom) and fragment.predicate=='unresolved_fragment':
                    attention.register(world,world.input_id,address,fragment,trace)
    grounded={v for n,_ in known for a in atoms(n) for _,v in a.roles if isinstance(v,Ref)}
    world.keep_fragment(node,text,prior_entities,grounded,occurrence=occurrence)
    for n,o in dict.fromkeys(known):world.admit(n,text,occurrence=o)
    if active:
        # Admitting an independently usable sibling must not replace the
        # source's matrix focus or discard its provisional participants.
        world.remember_discourse(node)



def native_at(node,address):
    for key in address:
        if isinstance(node,Atom) and isinstance(key,str):node=dict(node.roles)[key]
        elif isinstance(node,Form) and type(key) is int:node=node.args[key]
        elif isinstance(node,Form) and key=='domain':node=node.domain
        else:raise KeyError(key)
    return node


def scoped_owned_projection(world,node,ownership):
    """Restore temporal scope at the final owned-projection boundary.

    Addressed refinement may visit the operands of a historical description.
    Its exact source path retains that history even when an attention trigger,
    inferred native role or lexical interpretation is represented locally as
    an atom. Every such projection passes this common gate before proof roots
    are created; an open property cannot become current by being inspected.
    """
    if not isinstance(ownership,dict):return node
    record=getattr(world,'active_roots',{}).get(ownership.get('source'))
    address=ownership.get('address')
    if record is None or not isinstance(address,(tuple,list)):return node
    current=record.get('root');envelopes=[]
    for step in address:
        if isinstance(current,Form) and current.op=='past' and step==0:
            envelopes.append(current.op)
        try:current=native_at(current,(step,))
        except (KeyError,IndexError,TypeError):break
    if not envelopes:return node
    # Consumers that already retained the same outer scope are idempotent.
    present=[];value=node
    while isinstance(value,Form) and value.op=='past':
        present.append(value.op);value=value.args[0]
    for operator in reversed(envelopes[len(present):]):node=Form(operator,(node,))
    return node


def owned_frame_role_rows(seed,rows):
    """Give later owned readings the same optional-role entailment as claims.

    The frame contract controls which positive roles may be omitted. Keep
    the exact original ownership, so temporal, modal and reference guards
    still govern every shortened description at the final projection gate.
    """
    from .transitions import frame_projections
    for row in rows:
        yield row
        if len(row)==4:
            for part in frame_projections(seed,row[0]):
                yield part,row[1],'frame_role_projection',row[3]
            for part in common_attachment_projections(seed,row[0]):
                owner={**row[3],'common_attachment':{'original':encode(row[0]),
                    'projection':encode(part),'all_branches':True}}
                yield part,row[1],'owned_common_attachment',owner


def common_attachment_projections(seed,node):
    """Retain only a positive native core shared by both spatial readings.

    The original ambiguous description remains a premise. This derived view
    preserves its outer modal/past envelope and every shared required role.
    It selects neither a location nor one attachment and does not enter
    negation, quotation, a binder, a conditional or an unknown scope.
    """
    from .transitions import role_shape,role_types,frame_projections

    def core(value):
        if isinstance(value,Atom) and value.predicate=='qualified':
            fields=dict(value.roles)
            if (fields.get('occurrence') is False
                    and set(fields)<={'content','occurrence','place'}):
                return core(fields['content'])
            return ()
        if not isinstance(value,Atom):return ()
        fields=dict(value.roles);spec=seed['frames'].get(value.predicate)
        if not spec or not role_shape(spec,fields):return ()
        types=role_types(spec);plain=dict(fields)
        for role,operand in fields.items():
            if (types.get(role) not in {'meaning','reference'}
                    and isinstance(operand,Atom) and operand.predicate=='located'):
                location=dict(operand.roles)
                if (set(location)!={'subject','relation','location'}
                        or location['relation'] not in {Ref('in','spatial'),Ref('on','spatial'),Ref('at','spatial')}):
                    return ()
                plain[role]=location['subject']
        base=atom(value.predicate,**plain)
        return tuple(dict.fromkeys((base,*frame_projections(seed,base))))

    def visit(value):
        if isinstance(value,Form):
            if value.var is None and value.op in {'past','possible','capable'} and len(value.args)==1:
                return [Form(value.op,(part,)) for part in visit(value.args[0])]
            return []
        if not isinstance(value,Atom):return []
        fields=dict(value.roles)
        if value.predicate=='modal_unspecified' and not fields.get('negated'):
            return [atom(value.predicate,**{**fields,'content':part})
                    for part in visit(fields.get('content'))]
        if (value.predicate=='qualified' and fields.get('occurrence') is False):
            return [atom(value.predicate,**{**fields,'content':part})
                    for part in visit(fields.get('content'))]
        if (value.predicate!='unresolved_fragment'
                or fields.get('reason')!='spatial_attachment_ambiguous'):
            return []
        left=core(fields.get('content'));right=set(core(fields.get('alternative')))
        return [part for part in left if part in right]

    return visit(node)


def own_coordinated_references(world,root,start,middle,shared):
    """Record ownership at composition, not by equality of participant values.

    Each decision made by a successful child is attached to that child's
    structural path. A shared controller licenses dependency on both children.
    Later tree transformations must preserve the addressed subtree; otherwise
    the decision conservatively guards the entire transformed source.
    """
    from .model import decode
    decisions=world.active_decisions.get(world.input_id,())
    for i,d in enumerate(decisions):
        if i<start or d.get('kind')!='concept_reference' or not d.get('reference_open'):continue
        branch=0 if i<middle else 1
        prefix=('content',branch,'content')
        child=native_at(root,prefix)
        inherited=d.get('dependent_occurrences',())
        try:
            valid=bool(inherited) and all(native_at(child,r['address'])==decode(r['meaning']) for r in inherited)
        except (KeyError,IndexError,TypeError):valid=False
        rows=[{'address':[*prefix,*r['address']],'meaning':r['meaning']} for r in inherited] if valid else [{'address':list(prefix),'meaning':encode(child)}]
        if shared and branch==0:
            other=('content',1,'content')
            rows.append({'address':list(other),'meaning':encode(native_at(root,other))})
        d['dependent_occurrences']=rows


def occurrence_reference_decisions(world,source,root,address):
    """Return only validated construction-owned guards of an occurrence."""
    from .model import decode
    out=[]
    for d in world.active_decisions.get(source,()):
        if d.get('kind')!='concept_reference' or not d.get('reference_open'):continue
        rows=d.get('dependent_occurrences',())
        try:
            valid=bool(rows) and all(native_at(root,r['address'])==decode(r['meaning']) for r in rows)
        except (KeyError,IndexError,TypeError):valid=False
        # If a later transformation did not preserve the recorded addresses,
        # retain the older conservative source-level dependency.
        if not valid or any(tuple(r['address'])==address[:len(r['address'])] or address==tuple(r['address'][:len(address)]) for r in rows):out.append(d)
    return out


def occurrence_guards_at(world,source,record,address):
    """Resolve a concept occurrence's guards in the same coordinate system
    as positive projection. Do not validate or expand sibling decisions."""
    root=record['root'];path=tuple(address)
    for reason in ('descriptive_context_open','concept_reference_open','native_nominal_preference','native_search_pending'):
        if isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason')==reason and path[:1]==('content',):
            root=dict(root.roles)['content'];path=path[1:]
    return occurrence_reference_decisions(world,source,root,path)


def portable_occurrence(record,address):
    """Whether an immutable source occurrence belongs to its retained view.

    A mixed reading source keeps its complete original tree for provenance,
    while only selected positive conceptual subtrees cross the document
    boundary. This is an address restriction, never a grounding requirement.
    Missing restrictions preserve the ordinary single-document behavior.
    """
    if not record:return False
    allowed=record.get('portable_addresses')
    if allowed is None:return True
    path=tuple(address)
    return any(path[:len(prefix)]==tuple(prefix) for prefix in allowed)


def current_context_requirement(world,requirement):
    if requirement is None:return True
    origin=getattr(world,'active_roots',{}).get(requirement['source'])
    return bool(origin is not None and origin.get('trace') in world.traces
                and context_owner_root(origin)==requirement['root'])


def active_occurrence_dependencies(world,source,record,address,deps,at):
    """Validate the exact projected occurrence, including local reference guards."""
    from .concepts import concept_reference_current
    if not portable_occurrence(record,address):return None
    if not current_context_requirement(world,record.get('context_requirement')):return None
    guards=occurrence_guards_at(world,source,record,address)
    if guards and (at!=world.step or not all(concept_reference_current(world,d) for d in guards)):return None
    return tuple(dict.fromkeys((*deps,*(t for d in guards for t in d['dependencies'])))),bool(guards)


def active_constituents(world,source,record,*,at=None,validate=True):
    """Shared exact positive occurrences, guards and contextual envelope.

    A context is a scope identity, not evidence of an unconditional fact.
    This iterator is consumed by projection and the operational queue.
    """
    from .concepts import concept_reference_current
    at=world.step if at is None else at
    if not record or record.get('occurrence') or record.get('root') is None:return
    if not current_context_requirement(world,record.get('context_requirement')):return
    tr=record.get('trace')
    if tr not in world.traces or world.traces[tr].step>at or world.traces[tr].input_id!=source:return
    root=record['root'];prefix=();base=(tr,);scope=None;preferred=False
    attention=getattr(world,'active_attention',None) if at==world.step else None
    if isinstance(root,Atom) and root.predicate=='unresolved_fragment' and dict(root.roles).get('reason')=='descriptive_context_open':
        fields=dict(root.roles);anchor=fields.get('context_source',source)
        origin=world.active_roots.get(anchor,{})
        if origin.get('trace') not in world.traces:return
        scope=(anchor,context_owner_root(origin))
        base=tuple(dict.fromkeys((tr,origin['trace'])))
        root=fields['content'];prefix=('content',)
    if isinstance(root,Atom) and root.predicate=='unresolved_fragment':
        fields=dict(root.roles);reason=fields.get('reason')
        if reason in {'concept_reference_open','native_nominal_preference','native_search_pending'}:
            if at!=world.step:return
            preferred=True;root=fields['content'];prefix=(*prefix,'content')
    def preferred_parts(node,address=(),local=False,dependencies=()):
        for path,part in descriptive_addresses(node,address,event_scope=True):
            if (isinstance(part,Atom) and part.predicate=='unresolved_fragment'
                    and dict(part.roles).get('reason')=='native_nominal_preference'):
                if at==world.step:
                    fields=dict(part.roles);operand=fields.get('operand')
                    from .nominals import is_pending
                    if is_pending(operand):
                        from .concepts import _concept_reference_denied
                        slots=dict(operand.roles)
                        if _concept_reference_denied(world,slots['identity'],slots['head'].name):continue
                    yield from preferred_parts(fields['content'],(*path,'content'),True,dependencies)
            elif (isinstance(part,Atom) and part.predicate=='unresolved_fragment'
                    and dict(part.roles).get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives','reduced_relative_controller_open','reference_alternatives_open'}):
                # A branch is usable in its own coherent working world. Its
                # original source path survives selection; a tie does not
                # discard independently usable positive siblings.
                choice=attention.interpretation_choice(source,path) if attention is not None else None
                if choice is not None:
                    child,branch,proof=choice
                    yield from preferred_parts(child,branch,True,
                        tuple(dict.fromkeys((*dependencies,*proof))))
                elif dict(part.roles).get('reason')=='reduced_relative_controller_open':
                    yield path,part,local,dependencies
            else:yield path,part,local,dependencies
    for address,part,local_preferred,local_dependencies in preferred_parts(root,prefix):
        if not portable_occurrence(record,address):continue
        guards=occurrence_guards_at(world,source,record,address)
        if guards and (at!=world.step or validate and not all(concept_reference_current(world,d) for d in guards)):continue
        deps=tuple(dict.fromkeys((*base,*local_dependencies,*(t for d in guards for t in d['dependencies']))))
        if attention is not None:
            part,bindings=attention.rebound(source,address,part)
            deps=tuple(dict.fromkeys((*deps,*bindings)))
        yield address,part,deps,preferred or local_preferred or bool(guards),scope


def active_description_view(world, source, record, *, at=None, validate=True):
    """Shared source-owned descriptive view for answering and tentative learning.

    Only a reference preference (not a semantic scope) is transparent. Its
    original address and trace dependencies survive every consumer. An open
    context, attribution, occurrence or alternative is never unwrapped here.
    """
    at=world.step if at is None else at
    if not record or record.get('occurrence') or record.get('root') is None:return None
    trace=record.get('trace')
    if trace not in world.traces or world.traces[trace].step>at or world.traces[trace].input_id!=source:return None
    root=record['root'];prefix=();deps=(trace,);preferred=False
    if isinstance(root,Atom) and root.predicate=='unresolved_fragment':
        fields=dict(root.roles)
        if fields.get('reason')=='concept_reference_open':
            if at!=world.step:return None
            from .concepts import concept_reference_current
            choices=[d for d in world.active_decisions.get(source,()) if d.get('kind')=='concept_reference' and d.get('reference_open')]
            if not choices or validate and not all(concept_reference_current(world,d) for d in choices):return None
            root=fields['content'];prefix=('content',);preferred=True
            deps=tuple(dict.fromkeys((trace,*(t for d in choices for t in d['dependencies']))))
        elif fields.get('reason')=='native_nominal_preference':
            if at!=world.step:return None
            root=fields['content'];prefix=('content',);preferred=True
        elif fields.get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives','reference_alternatives_open'}:
            attention=getattr(world,'active_attention',None)
            choice=attention.interpretation_choice(source,()) if attention is not None and at==world.step else None
            if choice is None:return None
            root,prefix,proof=choice;deps=tuple(dict.fromkeys((*deps,*proof)));preferred=True
        elif fields.get('reason')=='descriptive_context_open':return None
    attention=getattr(world,'active_attention',None) if at==world.step else None
    if attention is not None:
        # A transparent reference wrapper may itself own a whole-clause
        # choice. Keep the chosen child's exact original address here too.
        if (isinstance(root,Atom) and root.predicate=='unresolved_fragment'
                and dict(root.roles).get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives','reference_alternatives_open'}):
            choice=attention.interpretation_choice(source,prefix)
            if choice is None:return None
            root,prefix,proof=choice;deps=tuple(dict.fromkeys((*deps,*proof)));preferred=True
        root,bindings=attention.rebound(source,prefix,root)
        deps=tuple(dict.fromkeys((*deps,*bindings)))
        # Addressed substitutions retain the enclosing NOT/modal/binder.
        # A consumer receives one coherent description, never naked branch
        # content extracted from a source whose force is still in scope.
        revised,bindings=attention.refined(source,prefix,root)
        if revised!=root:root=revised;preferred=True
        deps=tuple(dict.fromkeys((*deps,*bindings)))
    return root,prefix,deps,preferred


def active_interpretation_common(world,at):
    """Current positive agreement across explicitly retained alternatives.

    Agreement remains relative to this source's inspected frontier. It is
    neither a logical OR asserted by the author nor a certificate that every
    possible interpretation was enumerated. Nonfactive owners stay opaque.
    """
    if at!=world.step:return
    attention=getattr(world,'active_attention',None)
    if attention is None:return
    from .grounding import constraints
    for frontier in attention.interpretation_frontier(world):
        source=frontier['source'];address=tuple(frontier['address'])
        record=world.active_roots.get(source)
        if not record or record.get('occurrence') or not frontier.get('exhaustive'):continue
        trace=record.get('trace')
        if (trace not in world.traces or world.traces[trace].step>at
                or world.traces[trace].input_id!=source):continue
        if attention.interpretation_choice(source,address) is not None:continue
        # Check the owning path, rather than merely finding an equal value
        # somewhere under a source's negative/modal/conditional operand.
        node=record['root'];scope=None;base=(trace,);valid=True
        for step in address:
            if isinstance(node,Form) and node.op in {'and','contrast'} and type(step) is int and 0<=step<len(node.args):
                node=node.args[step];continue
            if isinstance(node,Atom):
                fields=dict(node.roles)
                if node.predicate=='qualified' and set(fields)=={'content','occurrence'} and fields['occurrence'] is False and step=='content':
                    node=fields['content'];continue
                reason=fields.get('reason') if node.predicate=='unresolved_fragment' else None
                if reason in {'concept_reference_open','native_nominal_preference','native_search_pending'} and step=='content':
                    if reason=='native_nominal_preference':
                        from .nominals import is_pending
                        from .concepts import _concept_reference_denied
                        operand=fields.get('operand')
                        if is_pending(operand):
                            roles=dict(operand.roles)
                            if _concept_reference_denied(world,roles['identity'],roles['head'].name):valid=False;break
                    node=fields['content'];continue
                if reason=='descriptive_context_open' and step=='content' and scope is None:
                    anchor=fields.get('context_source',source);origin=world.active_roots.get(anchor,{})
                    if origin.get('trace') not in world.traces:valid=False;break
                    scope=(anchor,context_owner_root(origin));base=tuple(dict.fromkeys((*base,origin['trace'])))
                    node=fields['content'];continue
            valid=False;break
        if not valid or node!=frontier['fragment']:continue
        candidates=[candidate for candidate in frontier['candidates'] if candidate.get('eligible') is not False]
        if len(candidates)<2:continue
        deps=tuple(dict.fromkeys((*base,*frontier.get('dependencies',()),
                                 *(tr for candidate in candidates for tr in candidate.get('dependencies',())))))
        checked=active_occurrence_dependencies(world,source,record,address,deps,at)
        if checked is None:continue
        deps,_=checked
        receipt={'interpretation_frontier':{'source':source,'address':address,
                    'branches':[tuple(candidate['address']) for candidate in candidates],
                    'exhaustive':frontier['exhaustive'],
                    'enumeration_complete':frontier.get('enumeration_complete',False)},
                 'frontier_preferred':True}
        view=attention.evidence_world(world,scope) if scope is not None else world
        for component in common_projections([candidate['meaning'] for candidate in candidates]):
            if not constraints(view,component):continue
            if scope is None:yield component,deps,source,address,trace,receipt
            else:
                for context in dict.fromkeys((scope[1],record['root'])):
                    yield atom('described_part',content=component,context=context),deps,source,address,trace,receipt


def bound_taxonomy(world, part, address=()):
    """Converge an unrestricted universal with its native class description.

    Only the bound member's own positive classifications entail a class edge.
    A restricted domain, existential, negation, modal, or relation to another
    participant does not. Retain the exact addressed body and its source.
    This is a derived view, not a source assertion or a constructed witness.
    """
    from .grounding import constraints
    if (not isinstance(part,Form) or part.op!='forall' or
            not isinstance(part.domain,Ref) or part.domain.sort!='kind' or
            not isinstance(part.var,Var)):
        return
    def walk(node,path,preferred=False):
        if isinstance(node,Form) and node.op=='and':
            for i,child in enumerate(node.args):yield from walk(child,(*path,i),preferred)
        elif isinstance(node,Atom):
            fields=dict(node.roles)
            if node.predicate=='qualified' and set(fields)=={'content','occurrence'} and fields['occurrence'] is False:
                yield from walk(fields['content'],(*path,'content'),preferred)
            elif node.predicate=='unresolved_fragment' and fields.get('reason')=='native_nominal_preference':
                # The existing preference may be challenged by independent
                # evidence. A binder never converts that guess into certainty.
                from .concepts import _concept_reference_denied
                from .nominals import is_pending
                operand=fields.get('operand')
                if is_pending(operand):
                    slots=dict(operand.roles)
                    if _concept_reference_denied(world,slots['identity'],slots['head'].name):return
                yield from walk(fields['content'],(*path,'content'),True)
            elif node.predicate=='isa' and fields.get('subject')==part.var:
                parent=fields.get('kind')
                if isinstance(parent,Ref) and parent.sort=='kind':
                    edge=atom('isa',subject=part.domain,kind=parent)
                    if preferred:
                        from .concepts import _concept_reference_denied
                        if _concept_reference_denied(world,part.domain,parent.name):return
                    if constraints(world,edge):yield path,edge,preferred
    yield from walk(part.args[0],(*address,0))


def bound_constituents(world, part, address=()):
    """Select usable positive descriptions while retaining every source binder.

    Descriptive qualification and a current nominal preference do not make
    an independently usable sibling wait for closure. A projected leaf owns
    its original occurrence address and is re-enclosed by every quantifier
    on that path. No domain member or existential witness is materialized.
    Other force operators and unresolved relationship wrappers stay opaque.
    """
    from .reasoning import semantic_key,WorkLimit,free_vars
    from .native_contracts import operator_shape,builtin_literal_problem
    from .grounding import constraints
    if not isinstance(part,Form) or part.op not in {'forall','exists'}:return
    # Reuse the native meaning-size/depth allowance. An oversized whole root
    # remains in the projection stream, where the reasoner reports its limit;
    # this read-only view neither mutates the queue nor enlarges that allowance.
    try:semantic_key(part)
    except WorkLimit:return
    stack=[(part,address,(),False)]
    while stack:
        node,path,binders,preferred=stack.pop()
        if isinstance(node,Form):
            if node.op in {'forall','exists'} and len(node.args)==1 and isinstance(node.var,Var):
                stack.append((node.args[0],(*path,0),(*binders,node),preferred))
            elif node.op in {'and','contrast'} and node.var is None:
                stack.extend((child,(*path,i),binders,preferred) for i,child in reversed(tuple(enumerate(node.args))))
            continue
        if not isinstance(node,Atom):continue
        fields=dict(node.roles)
        if node.predicate=='qualified':
            if set(fields)=={'content','occurrence'} and fields['occurrence'] is False:
                stack.append((fields['content'],(*path,'content'),binders,preferred))
            continue
        if node.predicate=='unresolved_fragment':
            if fields.get('reason')=='native_nominal_preference':
                from .concepts import _concept_reference_denied
                from .nominals import is_pending
                operand=fields.get('operand')
                if is_pending(operand):
                    slots=dict(operand.roles)
                    if _concept_reference_denied(world,slots['identity'],slots['head'].name):continue
                stack.append((fields.get('content'),(*path,'content'),binders,True))
            continue
        if not operator_shape(world,node)['valid'] or builtin_literal_problem(node):continue
        if preferred and node.predicate=='isa':
            from .concepts import _concept_reference_denied
            subject=fields.get('subject');head=fields.get('kind')
            binder=next((b for b in reversed(binders) if b.var==subject),None)
            if binder is not None and binder.op=='forall':subject=binder.domain
            if (isinstance(subject,Ref) and isinstance(head,Ref) and head.sort=='kind'
                    and _concept_reference_denied(world,subject,head.name)):continue
        selected=node
        for binder in reversed(binders):selected=Form(binder.op,(selected,),binder.var,binder.domain)
        if selected!=part and not free_vars(selected) and constraints(world,selected):
            yield path,selected,preferred


def situation_content(node):
    """One native interpretation of a planned situation's descriptive force."""
    mode='assertion'
    if isinstance(node,Form) and node.op=='generic':node=node.args[0];mode='generic'
    if isinstance(node,Atom) and node.predicate in {'intended','described'}:
        mode=node.predicate;node=dict(node.roles)['content']
        if isinstance(node,Atom) and node.predicate=='qualified':node=dict(node.roles)['content']
    return node,mode


def composed_situation_rows(trace,compiled,local,*,identity=None):
    """Render the shared native plan, retaining identities and occurrence paths."""
    _,edges,attrs,_,groups,paths=compiled
    addresses,edge_paths,attr_paths=paths;identity=trace if identity is None else identity
    def content(n):
        if isinstance(n,Atom) and n.predicate=='qualified':return content(dict(n.roles)['content'])
        if isinstance(n,Form) and n.op in {'and','contrast'}:return Form(n.op,tuple(content(x) for x in n.args))
        return n
    for key,node,members,generic in groups:
        if any(member not in local for member in members):continue
        sid=Ref(identity+':group:'+str(key[1]),'situation')
        deps=tuple(dict.fromkeys((trace,*(d for m in members for d in local[m][1]))));local[key]=(sid,deps)
        yield atom('situation',id=sid,content=content(node),mode='generic' if generic else 'assertion'),deps,'composite_situation',addresses[key]
        for member in members:
            target,d=local[member]
            yield atom('situation_member',group=sid,member=target),tuple(dict.fromkeys((trace,*d))),'situation_membership',addresses[key]
    for index,(a,b,kind) in enumerate(edges):
        if a not in local or b not in local:continue
        x,xd=local[a];y,yd=local[b];deps=tuple(dict.fromkeys((trace,*xd,*yd)))
        yield atom('situation_link',source=x,target=y,kind=kind,facet='when' if kind in {'before','temporal_context'} else 'how' if kind=='method' else 'why'),deps,'explicit_situation_link',edge_paths[index]
    for index,(i,k,v) in enumerate(attrs):
        if i not in local:continue
        x,xd=local[i]
        yield atom('qualifier',id=x,kind=k,value=v),tuple(dict.fromkeys((trace,*xd))),'explicit_situation_qualifier',attr_paths[index]


def fixed_situation_roles(world,rows,*,all_frames=False):
    """Known roles of an existential action never disclose its bound witnesses.

    Keep all input ownership metadata on the shared frame/role projection.
    Ordinary graphs retain their lightweight view unless that frame also
    occurs under an existential binder in the same projection batch.
    """
    from .reasoning import free_vars
    from .grounding import constraints
    scoped=[];plain=[]
    for item in rows:
        node,deps,_=item[:3]
        if not isinstance(node,Atom) or node.predicate!='situation':continue
        row=dict(node.roles);body=row['content'];bound=set()
        while isinstance(body,Form) and body.op=='exists':
            if body.var in bound or not isinstance(body.domain,Ref) or body.domain.sort!='kind':break
            bound.add(body.var);body=body.args[0]
        if (not isinstance(body,Atom) or body.predicate not in world.seed['frames']
                or not free_vars(body)<=bound or not constraints(world,row['content'])):continue
        if bound and row['mode']=='occurrence':continue
        (scoped if bound else plain).append((row,body,deps,item[3:]))
    frames={body.predicate for _,body,_,_ in scoped}
    for row,body,deps,owner in scoped+[r for r in plain if all_frames or r[1].predicate in frames]:
        yield atom('situation_frame',id=row['id'],frame=Ref(body.predicate,'action'),mode=row['mode']),deps,'descriptive_frame_view',*owner
        for role,value in body.roles:
            if not free_vars(value):yield atom('situation_role',id=row['id'],role=role,value=value),deps,'fixed_descriptive_role',*owner


def active_situation_rows(world,source,record,part,address,deps,at,preferred=False,*,include_atomic=False):
    """Reuse the situation plan for a retained conceptual source, without admission.

    Memory keeps the whole source even when quantified children cannot be
    copied as independent claims. Its factive descriptions, method topology
    and fixed roles remain queryable with the same source/occurrence guards.
    """
    from .world import Gap
    from .reasoning import free_vars
    from .grounding import constraints
    if (not composite(part) and not (isinstance(part,Form) and part.op=='exists')
            and not (include_atomic and isinstance(part,Atom) and part.predicate in world.seed['frames'])):return
    try:compiled=plan(part,owned=True)
    except Gap:return
    attention=getattr(world,'active_attention',None) if at==world.step else None
    assumptions=getattr(attention,'interpretation_assumptions',{})
    branched=any(key[0]==source for key in assumptions)
    def source_path(relative):
        # A reconstructed child can have a shorter path than its immutable
        # source: selecting choice.content removes that wrapper in the view.
        # Follow only actual branch assumptions and preserve their complete
        # original addresses before addressing each planned constituent.
        if not branched:return (*address,*relative)
        path=tuple(address)
        try:node=native_at(record['root'],path)
        except (KeyError,IndexError,TypeError):return None
        for step in (*relative,None):
            while (source,path) in assumptions:
                assumption=assumptions[(source,path)]
                selected=tuple(assumption['branch_address'])
                if len(selected)<=len(path) or selected[:len(path)]!=path:return None
                try:node=native_at(record['root'],selected)
                except (KeyError,IndexError,TypeError):return None
                if node!=assumption['meaning']:return None
                path=selected
            if step is None:return path
            try:node=native_at(node,(step,))
            except (KeyError,IndexError,TypeError):return None
            path=(*path,step)
    owned_address=source_path(())
    if owned_address is None:return
    leaves,_,_,_,_,paths=compiled;addresses=paths[0];trace=record['trace']
    identity=trace+':active:'+repr(owned_address);local={};rows=[]
    for index,(node,occurrence,_) in enumerate(leaves):
        path=source_path(addresses[index])
        if path is None:continue
        checked=active_occurrence_dependencies(world,source,record,path,deps,at)
        if occurrence or checked is None or free_vars(node) or not constraints(world,node):continue
        dependencies,guarded=checked;content,mode=situation_content(node)
        sid=Ref(identity+':'+str(index),'situation');local[index]=(sid,dependencies)
        rows.append((atom('situation',id=sid,content=content,mode=mode),dependencies,'active_owned_situation',path,preferred or guarded))
        if mode in {'assertion','generic'} and node!=part:
            yield node,dependencies,'active_factive_situation_part',path,preferred or guarded
    for node,dependencies,rule,path in composed_situation_rows(trace,compiled,local,identity=identity):
        path=source_path(path)
        if path is None:continue
        checked=active_occurrence_dependencies(world,source,record,path,dependencies,at)
        if checked is not None:
            dependencies,guarded=checked
            rows.append((node,dependencies,'active_'+rule,path,preferred or guarded))
    if len([key for key in local if type(key) is int])==len(leaves) and not free_vars(part) and constraints(world,part):
        yield part,tuple(dict.fromkeys((*deps,*(d for _,dependencies in local.values() for d in dependencies)))),'active_owned_situation_description',owned_address,preferred
    yield from rows
    yield from fixed_situation_roles(world,rows,all_frames=include_atomic)


def exact_named_concept_role(world,node,at):
    """Name the exact operand of an explicit descriptive frame.

    As with an exact category assertion, knowing a label's internal modifier
    is not necessary to refer to that label. No head substitution, role-type
    inference, effect, or structured-operand weakening is licensed here.
    """
    from .nominals import is_pending, pending_compatibility, shape
    from .grounding import constraints
    from .relational import description_report
    if not isinstance(node,Atom):return None
    spec=world.seed['frames'].get(node.predicate,{})
    fields=dict(node.roles)
    subject=fields.get('subject')
    if (not isinstance(subject,Ref) or subject.sort!='kind' or not spec
            or spec.get('effects') or set(fields)!=set(spec['roles'])):return None
    pending=[(k,v) for k,v in fields.items() if is_pending(v)]
    if len(pending)!=1:return None
    key,value=pending[0]
    if (key not in spec.get('concept_roles',()) or spec['roles'][key]!='entity'
            or any(not isinstance(v,Ref) or v.sort!='kind' for k,v in fields.items() if k!=key)
            or pending_compatibility(value,'entity') is not None):return None
    slots=dict(value.roles);identity=slots['identity'];head=slots['head'];form=shape(world.seed,identity.name)
    if not form or form['blocked'] or head!=Ref(form['head'],'kind'):return None
    state,proof,_=description_report(world,node,at)
    if state is False:return None
    literal=atom(node.predicate,**{**fields,key:identity})
    if not constraints(world,literal):return None
    return literal,proof


def measured_property_name(world,node,at):
    """A positive measurement description names the exact property it measures.

    Restricting the property's arguments does not change its family/name.
    Use the existing property-distributive frame contract, not arbitrary
    restriction weakening: no patient substitution, taxonomy, universal
    capability, negative projection or admission of the attachment itself.
    The source retains the original restricted operand and unresolved roles.
    """
    from .nominals import is_pending, pending_compatibility, shape
    from .relational import property_dimension, description_report, kind_evidence
    from .grounding import constraints
    if not isinstance(node,Atom):return None
    spec=world.seed['frames'].get(node.predicate,{})
    fields=dict(node.roles);owner=fields.get('subject')
    if (not spec or spec.get('effects') or set(fields)!=set(spec['roles'])
            or not isinstance(owner,Ref) or owner.sort!='kind'):return None
    roles=spec.get('distributive_property_roles',())
    if len(roles)!=1:return None
    role=roles[0];value=fields.get(role)
    if not isinstance(value,Atom) or value.predicate!='restricted':return None
    restricted=dict(value.roles)
    if set(restricted)!={'subject','content'}:return None
    bearer=restricted['subject'];attachment=restricted['content']
    if (not isinstance(attachment,Atom) or attachment.predicate!='unresolved_fragment'
            or dict(attachment.roles).get('reason')!='recursive_nominal_attachment_open'
            or dict(attachment.roles).get('subject')!=bearer):return None
    # A named measurement dimension may itself have open intrinsic meaning.
    # Retain the complete label; its grounded head is only a shape check.
    if is_pending(bearer) and pending_compatibility(bearer,'entity') is None:
        slots=dict(bearer.roles);identity=slots['identity'];head=slots['head']
        form=shape(world.seed,identity.name)
        if not form or form['blocked'] or Ref(form['head'],'kind')!=head:return None
    elif isinstance(bearer,Ref) and bearer.sort=='kind':identity=head=bearer
    else:return None
    if property_dimension(world,head,at) is None:return None
    _,dimension_proof=kind_evidence(world,head,'property dimension',at)
    state,proof,_=description_report(world,node,at)
    if state is False:return None
    literal=atom(node.predicate,**{**fields,role:identity})
    if not constraints(world,literal):return None
    return literal,tuple(dict.fromkeys((*proof,*dimension_proof)))


def measured_name_disputed(world,literal,original,at):
    """An opposing exact surface may still have a different property parse.

    Do not translate a negated property_of into a negated whole-label fact.
    If its ungrounded owner and adjacent property words also name the
    projected measurement, keep that preferred positive projection open.
    Explicit signed native matches are left to the normal conflict solver.
    """
    from .language import Grounder
    from .relational import kind_evidence
    spec=world.seed['frames'].get(literal.predicate,{})
    role,=spec['distributive_property_roles']
    fields=dict(literal.roles);identity=fields[role];words=identity.name.split()
    def restriction_key(node):
        # Positions are occurrence metadata only for these exact constructors.
        # The complete attachment, participants and surface remain in the key.
        if isinstance(node,Atom):
            data=dict(node.roles)
            positional=(node.predicate=='unresolved_nominal' or
                        node.predicate=='unresolved_fragment' and data.get('reason')=='recursive_nominal_attachment_open')
            return atom(node.predicate,**{k:restriction_key(v) for k,v in node.roles
                        if not positional or k not in {'start','end'}})
        if isinstance(node,Form):return Form(node.op,tuple(restriction_key(v) for v in node.args),node.var,restriction_key(node.domain))
        return node
    original_key=restriction_key(original)
    for source,record in getattr(world,'active_roots',{}).items():
        for _,part,_,_,scope in active_constituents(world,source,record,at=at):
            if scope is not None or not isinstance(part,Form) or part.op!='not' or len(part.args)!=1:continue
            body=part.args[0]
            if not isinstance(body,Atom) or body.predicate!=literal.predicate:continue
            other=dict(body.roles);operand=other.get(role)
            if {k:v for k,v in other.items() if k!=role}!={k:v for k,v in fields.items() if k!=role}:continue
            if restriction_key(body)==original_key:return True
            if len(words)<2 or not isinstance(operand,Atom) or operand.predicate!='property_of':continue
            props=dict(operand.roles);bearer=props.get('subject');prop=props.get('property')
            if not all(isinstance(x,Ref) and x.sort=='kind' for x in (bearer,prop)):continue
            if bearer.name.split()+prop.name.split()!=words:continue
            if kind_evidence(world,bearer,'entity',at)[0] is not None:continue
            low=[str(t).casefold() for t in Grounder(world).tokens(record['source'])]
            if sum(low[i:i+len(words)]==words for i in range(len(low)-len(words)+1))==1:return True
    return False


def scoped_prevalence_candidate(world,view,source,record,address,part,scope,at):
    """Activate the M83 interpretation under exactly the retained context.

    The unknown domain remains open. Opposing whole-label or head meanings
    in that same context block this provisional reading, including a denial
    whose nominal is still represented by its pending operand.
    """
    from .contextual_composition import prevalence_candidate,prevalence_surface_open
    from .language import Grounder
    from .nominals import is_pending
    from .concepts import _concept_reference_denied
    if (at!=world.step or not isinstance(part,Atom) or part.predicate!='isa'
            or not all(isinstance(v,Ref) and v.sort=='kind' for _,v in part.roles)
            or len(world.active_roots)>64):return None
    try:
        if native_at(record['root'],address)!=part:return None
    except (KeyError,IndexError,TypeError):return None
    tokens=Grounder(world).tokens(record['source'])
    if prevalence_surface_open(world,record['source'],tokens):return None
    candidate=prevalence_candidate(view,part,tokens)
    if candidate is None:return None
    q,qualifier,span=candidate;fields=dict(part.roles);owner=fields['subject'];kind=fields['kind'];head=dict(q.roles)['kind']
    if any(_concept_reference_denied(view,owner,v.name) for v in (kind,head)):return None
    # Compare only the current native occurrences in the exact opener scope.
    # No flattened cross-context negative or positive inference is needed.
    def denied(node):
        if isinstance(node,Form) and node.op=='and':return any(denied(v) for v in node.args)
        if not isinstance(node,Atom) or node.predicate!='isa':return False
        r=dict(node.roles);v=r.get('kind')
        if is_pending(v):v=dict(v.roles).get('identity')
        return r.get('subject')==owner and v in (kind,head)
    for other,rec in world.active_roots.items():
        for _,n,_,_,local in active_constituents(world,other,rec,at=at):
            if local==scope and isinstance(n,Form) and n.op=='not' and len(n.args)==1 and denied(n.args[0]):return None
    return q,{'original':encode(part),'qualifier':qualifier,'source_span':span,'status':'provisional_prevalence_restriction','closed':False}


def corroborated_nominal_head(world,source,record,address,part,head,at):
    """A contextual preference for an existing open nominal-head candidate.

    The whole category label must already be explicitly owned by the source.
    The same owner must have an independently described native property-role
    operation. Earlier independently grounded examples of the candidate head
    performing that operation can corroborate, not prove, the head reading.
    Neither an operation alone nor a single example establishes membership.
    This is a bounded preferred projection; no kind edge, definition, effect
    or assertion is installed, and the original nominal remains open.
    """
    from .nominals import is_pending,shape
    from .relational import kind_evidence,description_report,property_dimension
    from .grounding import constraints
    from .reasoning import free_vars
    from .language import unresolved
    from .concepts import _concept_reference_denied
    roots=world.active_roots
    trace=record['trace'];before=world.traces[trace].step-1
    if (at!=world.step or before<1 or len(roots)>64 or len(world.assertions)>256
            or occurrence_guards_at(world,source,record,address)):return None
    # An earlier literal source remains independent when its root is retained
    # in the same collection. Do not confuse source ownership with circular
    # support. Only exact, positive, non-occurring native constituents can
    # corroborate; active preferences and rebound values cannot.
    independent_cache={}
    def independent_trace(t):
        if t in independent_cache:return independent_cache[t]
        independent_cache[t]=False  # cycles cannot bootstrap corroboration
        tr=world.traces.get(t)
        if (tr is None or tr.step>before or tr.phase!=0
                or tr.rule not in {'source_meaning','seed_taxonomy'}):return False
        prior=roots.get(tr.input_id)
        if prior is not None:
            claim=world.claims.get(t)
            anchor=world.traces.get(prior.get('trace'))
            if (tr.interpretation or claim is None or claim[1]
                    or prior.get('occurrence') or prior.get('context_requirement') is not None
                    or anchor is None or anchor.input_id!=tr.input_id
                    or anchor.step!=tr.step or anchor.interpretation):return False
            node=claim[0]
            if unresolved(node) or free_vars(node):return False
            if not any(part==node and portable_occurrence(prior,path)
                       and not occurrence_guards_at(world,tr.input_id,prior,path)
                       for path,part in descriptive_addresses(prior['root'])):return False
        elif tr.interpretation:
            # The collection's existing portable knowledge admission replays
            # approved raw sources. Only its explicit provenance record can
            # license the source-only marker, not arbitrary live assertions.
            origin=getattr(world,'prose_sources',{}).get(tr.input_id,{})
            claim=world.claims.get(t)
            if (set(tr.interpretation)!={'source_only_learning'}
                    or origin.get('evidence_kind') not in {'external_category','external_description'}
                    or origin.get('projected') is not False or claim is None or claim[1]
                    or unresolved(claim[0]) or free_vars(claim[0])):return False
        valid=all(independent_trace(dep) for dep in tr.dependencies)
        independent_cache[t]=valid
        return valid
    def independent(proof):
        return all(independent_trace(t) for t in proof)
    prior_roles=[(step,n,t) for step,n,t in world.assertions
                 if step<=before and independent((t,)) and isinstance(n,Atom)
                 and world.seed['frames'].get(n.predicate,{}).get('distributive_property_roles')]
    if len(prior_roles)<2:return None
    fields=dict(part.roles);owner=fields['subject'];nominal=fields['kind']
    slots=dict(nominal.roles);identity=slots['identity']
    if head!=slots['head'] or head.name in {'entity','physical','object','artifact'}:return None
    form=shape(world.seed,identity.name)
    if not form or form['blocked'] or form['licensed']:return None
    if (kind_evidence(world,owner,head.name,at)[0] is not None
            or kind_evidence(world,identity,head.name,at)[0] is not None):return None
    # Two descriptions in the same sentence may coexist without either
    # implying the other. Require the literal, exact nominal classification
    # and the positive operation to be separate source-owned siblings.
    owned=[(path,n,deps) for path,n,deps,pref,scope in active_constituents(world,source,record,at=at)
           if scope is None and not pref and not occurrence_guards_at(world,source,record,path)]
    if len(owned)>16:return None
    exact=atom('isa',subject=owner,kind=identity)
    if not any(n==exact for _,n,_ in owned):return None
    denied=set()
    for _,n,t in world.assertions:
        if world.traces[t].step<=at and isinstance(n,Form) and n.op=='not' and len(n.args)==1:denied.add(n.args[0])
    for other,rec in roots.items():
        for _,n,_,_,scope in active_constituents(world,other,rec,at=at):
            if scope is None and isinstance(n,Form) and n.op=='not' and len(n.args)==1:denied.add(n.args[0])
    def name(v):return dict(v.roles).get('identity') if is_pending(v) else v
    if any(isinstance(n,Atom) and n.predicate=='isa'
           and name(dict(n.roles).get('subject')) in {owner,identity}
           and name(dict(n.roles).get('kind')) in {identity,head} for n in denied):return None
    def role_denied(n):
        return any(isinstance(d,Atom) and d.predicate==n.predicate
                   and name(dict(d.roles).get('subject'))==dict(n.roles).get('subject') for d in denied)
    graph=world.kind_edges(before)
    def property_role(n,step,allow_restriction=False):
        # Reuse the declared native property-distributive frame and the
        # existing measured-name projection, never guess an unknown action.
        if not isinstance(n,Atom):return None
        spec=world.seed['frames'].get(n.predicate,{})
        args=dict(n.roles);roles=spec.get('distributive_property_roles',())
        if (not spec or spec.get('effects') or set(args)!=set(spec['roles'])
                or len(roles)!=1 or free_vars(n)):return None
        role=roles[0];value=args[role];dim=property_dimension(world,value,step)
        state,proof,_=description_report(world,n,step)
        if state is False:return None
        if dim is not None and not unresolved(n) and state is True:return role,dim,proof
        if not allow_restriction:return None
        measured=measured_property_name(world,n,step)
        if measured is None:return None
        bearer=dict(value.roles)['subject']
        dim=property_dimension(world,dict(bearer.roles)['head'] if is_pending(bearer) else bearer,step)
        if dim is not None:return role,dim,measured[1]
        return None
    for path,action,deps in owned:
        if (not isinstance(action,Atom) or dict(action.roles).get('subject')!=owner
                or role_denied(action)):continue
        signature=property_role(action,at,True)
        if signature is None:continue
        role,dimension,action_proof=signature
        witnesses=[];used=set();dimensions=set()
        for step,example,t in prior_roles:
            if example.predicate!=action.predicate:continue
            bearer=dict(example.roles).get('subject')
            if (not isinstance(bearer,Ref) or bearer.sort!='kind' or bearer in {owner,identity,head,*used}
                    or role_denied(example) or _concept_reference_denied(world,bearer,head.name)):continue
            state,proof=kind_evidence(world,bearer,head.name,before,graph=graph)
            if state is not True or not independent(proof):continue
            # A type assertion alone is not a functional example; all of its
            # native property roles must be independently grounded.
            observed=property_role(example,before)
            if observed is None or observed[0]!=role or observed[1] in dimensions or not independent(observed[2]):continue
            used.add(bearer);dimensions.add(observed[1])
            evidence=tuple(dict.fromkeys((t,*proof,*observed[2])))
            witnesses.append({'meaning':encode(example),'category':encode(atom('isa',subject=bearer,kind=head)),
                              'dimension':encode(observed[1]),'dependencies':evidence})
            if len(witnesses)==2:break
        if len(witnesses)<2:continue
        q=atom('isa',subject=owner,kind=head)
        if not constraints(world,q):continue
        # Preserve the premise, exact action address and prior examples.
        # This is corroboration of an explicit category reading, not a
        # learned implication from the operation to a category.
        all_deps=tuple(dict.fromkeys((*deps,*action_proof,*(t for w in witnesses for t in w['dependencies']))))
        return q,all_deps,{'status':'context_corroborated_nominal_head','closed':False,
                          'nominal':encode(nominal),'whole_label':encode(exact),
                          'operation':encode(action),'operation_address':path,
                          'property_role':role,'property_dimension':encode(dimension),
                          'examples':witnesses}
    return None


def active_role_rows(world,at,*,ownership=False):
    """Compute the preferred native description with its original open roles.

    No weakening to a naked head, no unknown action assertion, no effects.
    These premises exist only in the active view, with exact source traces;
    they remain speculative even if a query can derive a result from them.
    """
    from .grounding import constraints, conceptual_operand, atoms
    from .reasoning import free_vars
    from .language import unresolved
    from .relational import description_report, contract, description_operands
    from .transitions import role_types
    from .nominals import is_pending
    attention=getattr(world,'active_attention',None) if at==world.step else None
    def row(node,deps,rule,source,address,trace,preferred=False,metadata=None):
        if ownership:return node,deps,rule,{'source':source,'address':address,'trace':trace,'reference_preferred':preferred,**(metadata or {})}
        return node,deps,rule
    from .relational_frontier import active_number_rows
    for node,deps,rule,owner in active_number_rows(world,at):
        yield (node,deps,rule,owner) if ownership else (node,deps,rule)
    for part,deps,source,address,trace,metadata in active_interpretation_common(world,at):
        yield row(part,deps,'active_common_interpretation',source,address,trace,True,metadata)
    for source,record in getattr(world,'active_roots',{}).items():
        trace=record.get('trace')
        if not trace or world.traces[trace].step>at or record['occurrence']:continue
        for address,part,source_deps,reference_preferred,scope in active_constituents(world,source,record,at=at):
            deps=source_deps;refined=False
            original=part
            if attention is not None:
                candidate,evidence=attention.refined(source,address,part)
                if candidate!=part:
                    part=candidate;refined=True;deps=tuple(dict.fromkeys((*source_deps,*evidence)))
            # A direct signed description can name an exact compound before
            # the compound's head has settled. Expose the denial of that
            # identity in the same preferred view used for model challenges;
            # do not substitute its guessed head or turn it into a claim.
            if (at==world.step and isinstance(original,Form) and original.op=='not'
                    and len(original.args)==1 and isinstance(original.args[0],Atom)
                    and original.args[0].predicate=='isa'
                    and not occurrence_guards_at(world,source,record,address)):
                from .nominals import pending_compatibility
                fields=dict(original.args[0].roles)
                if set(fields)=={'subject','kind'}:
                    identities={key:dict(value.roles)['identity']
                                if is_pending(value) and pending_compatibility(value,'entity') is None else value
                                for key,value in fields.items()}
                    if identities!=fields and all(isinstance(value,Ref) and value.sort=='kind' for value in identities.values()):
                        signed=Form('not',(atom('isa',**identities),))
                        view=attention.evidence_world(world,scope) if attention is not None and scope is not None else world
                        if constraints(view,signed):
                            if scope is None:
                                yield row(signed,source_deps,'active_named_identity_denial',source,address,trace,True)
                            else:
                                for context in dict.fromkeys((scope[1],record['root'])):
                                    yield row(atom('described_part',content=signed,context=context),source_deps,'active_named_identity_denial',source,address,trace,True)
            if (scope is None and not reference_preferred and isinstance(original,Form)
                    and original.op=='not' and len(original.args)==1
                    and not occurrence_guards_at(world,source,record,address)):
                named=exact_named_concept_role(world,original.args[0],at)
                if named is not None:
                    literal,proof=named
                    yield row(Form('not',(literal,)),tuple(dict.fromkeys((*source_deps,*proof))),
                              'active_exact_named_role_denial',source,(*address,0),trace,False)
            # The universal and the direct category syntax use one native
            # class relation. Keep the universal source and exact body path.
            for path,edge,local_preferred in bound_taxonomy(world,part,address):
                checked=active_occurrence_dependencies(world,source,record,path,deps,at)
                if checked is None or local_preferred and at!=world.step:continue
                dependencies,_=checked
                if scope is None:
                    yield row(edge,dependencies,'active_bound_taxonomy',source,path,trace,True)
                else:
                    for context in dict.fromkeys((scope[1],record['root'])):
                        yield row(atom('described_part',content=edge,context=context),dependencies,'active_bound_taxonomy',source,path,trace,True)
            # The same exact owned binder that carries an open descriptor can
            # carry a usable relation/count/state sibling. Keep quantifiers
            # intact rather than exporting their bodies as independent facts.
            for path,component,local_preferred in bound_constituents(world,part,address):
                checked=active_occurrence_dependencies(world,source,record,path,deps,at)
                if checked is None or local_preferred and at!=world.step:continue
                dependencies,guarded=checked
                if scope is None:
                    yield row(component,dependencies,'active_owned_quantified_constituent',source,path,trace,reference_preferred or local_preferred or guarded)
                else:
                    for context in dict.fromkeys((scope[1],record['root'])):
                        yield row(atom('described_part',content=component,context=context),dependencies,'active_owned_quantified_constituent',source,path,trace,reference_preferred or local_preferred or guarded)
            # A selected reduced-relative controller already owns a complete
            # native frame at its branch address. Give it the same situation
            # interface as other owned frames, only inside its chosen view.
            assumption_rows=getattr(attention,'interpretation_assumptions',{})
            selected_relative=any(key[0]==source and tuple(value['branch_address'])==address
                and isinstance(fragment:=attention.targets.get(key,{}).get('fragment'),Atom)
                and dict(fragment.roles).get('reason')=='reduced_relative_controller_open'
                for key,value in assumption_rows.items())
            for component,dependencies,rule,path,preferred in active_situation_rows(world,source,record,part,address,deps,at,reference_preferred,include_atomic=selected_relative):
                if scope is None:
                    yield row(component,dependencies,rule,source,path,trace,preferred)
                    if (rule=='active_factive_situation_part' and not preferred
                            and not occurrence_guards_at(world,source,record,path)):
                        named=exact_named_concept_role(world,component,at)
                        if named is not None:
                            literal,proof=named
                            yield row(literal,tuple(dict.fromkeys((*dependencies,*proof))),
                                      'active_exact_named_role',source,path,trace,False)
                else:
                    for context in dict.fromkeys((scope[1],record['root'])):
                        yield row(atom('described_part',content=component,context=context),dependencies,rule,source,path,trace,preferred)
            if scope is None and isinstance(part,Form) and part.op=='request':
                # A retained directive exposes its main requested act with the
                # source-owning turn speaker. It is not a goal, event or fact.
                content=request_content_operand(part)
                if content is not None:
                    owner=turn_speaker(world,trace)
                    yield row(atom('request_content',owner=owner,content=content),deps,
                              'active_request_content',source,address,trace,True)
            if scope is not None:
                # Project the original source as well as a locally refined
                # view. Neither escapes its context, and the refinement owns
                # the exact later evidence used in settlement.
                view=attention.evidence_world(world,scope) if attention is not None else world
                for value,dependencies in dict.fromkeys(((original,source_deps),(part,deps))):
                    if not free_vars(value) and constraints(view,value):
                        for context in dict.fromkeys((scope[1],record['root'])):
                            yield row(atom('described_part',content=value,context=context),dependencies,'active_scoped_context_description',source,address,trace,reference_preferred)
                if not reference_preferred and not refined:
                    prevalence=scoped_prevalence_candidate(world,view,source,record,address,part,scope,at)
                    if prevalence is not None:
                        candidate,metadata=prevalence
                        yield row(atom('described_part',content=candidate,context=scope[1]),deps,
                                  'active_scoped_context_description',source,address,trace,True,
                                  {'prevalence_hypothesis':metadata})
                continue
            # A retained scope is itself usable source meaning. Preserve the
            # complete operator/binder instead of requiring its body to cross
            # the independent-assertion gate or exporting a positive child.
            scoped=(isinstance(part,Form) and part.op in {
                'forall','exists','not','possible','capable','permitted',
                'obligatory','necessary','possibility','capability',
                'permission','obligation','necessity'}
                or isinstance(part,Atom) and part.predicate in {'modal_unspecified','quotation'})
            if scoped:
                if (not free_vars(part) and constraints(world,part)
                        and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(part))):
                    yield row(part,deps,'active_owned_scoped_description',source,address,trace,reference_preferred)
                    # A modal's fixed descriptive roles remain selectable in
                    # the same intact envelope. Reuse the situation planner;
                    # no frame, witness or role escapes as a bare premise.
                    if isinstance(part,Atom) and part.predicate=='modal_unspecified':
                        content=dict(part.roles).get('content');child=(*address,'content')
                    elif isinstance(part,Form) and part.op not in {'forall','exists','not'}:
                        content=part.args[0];child=(*address,0)
                    else:continue
                    for component,dependencies,rule,path,preferred in active_situation_rows(
                            world,source,record,content,child,deps,at,reference_preferred,include_atomic=True):
                        yield row(atom('described_part',content=component,context=part),dependencies,
                                  'active_scoped_situation_content',source,path,trace,preferred)
                continue
            # A known action core can be queried in the exact unresolved
            # attachment context that owns it. Never publish a naked frame
            # or unwrap a quantifier, negative, modal or temporal envelope.
            if (isinstance(part,Atom) and part.predicate=='unresolved_fragment'
                    and dict(part.roles).get('reason')=='native_event_attachment_open'):
                core=dict(part.roles).get('content')
                path=(*address,'content')
                def bound_frame(node):
                    if isinstance(node,Atom):return node.predicate in world.seed['frames']
                    return (isinstance(node,Form) and node.op in {'exists','forall'}
                            and len(node.args)==1 and bound_frame(node.args[0]))
                # Keep the complete binder in the guarded meaning. Its
                # variable is never a new witness or an unqualified event.
                if (bound_frame(core)
                        and portable_occurrence(record,path) and not free_vars(core)
                        and constraints(world,core) and not unresolved(core)):
                    yield row(atom('described_part',content=core,context=part),deps,'active_owned_event_core',source,path,trace,True)
            # A retained unlicensed nominal's grounded suffix is already a
            # review candidate. Expose it only inside that nominal hypothesis,
            # not as ordinary type evidence for this or any other model.
            if at==world.step and isinstance(part,Atom) and part.predicate=='isa':
                from .nominals import shape, owned_head_shape, licensed_head_suffixes, lesson_refs
                from .relational import kind_evidence
                from .concepts import _concept_reference_denied
                fields=dict(part.roles);nominal=fields.get('kind')
                if is_pending(nominal):
                    slots=dict(nominal.roles);identity=slots['identity'];head=slots['head'];subject=fields.get('subject')
                    spec=owned_head_shape(world.seed,nominal)
                    if (spec and not spec['blocked'] and spec['head']==head.name
                            and isinstance(subject,Ref) and subject.sort=='kind'
                            and not _concept_reference_denied(world,identity,head.name)
                            and not _concept_reference_denied(world,subject,head.name)
                            and kind_evidence(world,identity,head.name,at)[0] is None
                            and kind_evidence(world,subject,head.name,at)[0] is not False):
                        for label in ((spec['head'],) if spec.get('head_unimplemented') else licensed_head_suffixes(world.seed,identity.name)):
                            if (_concept_reference_denied(world,identity,label)
                                    or _concept_reference_denied(world,subject,label)
                                    or kind_evidence(world,subject,label,at)[0] is False):continue
                            for ref in dict.fromkeys((identity,subject)):
                                candidate=atom('isa',subject=ref,kind=Ref(label,'kind'))
                                if constraints(world,candidate):
                                    yield row(atom('described_part',content=candidate,context=nominal),deps,'active_nominal_head_hypothesis',source,(*address,'kind'),trace,True,
                                              {'context_guard':encode(nominal),'lexical_refs':lesson_refs(world,candidate)})
                        if not reference_preferred and not refined:
                            corroboration=corroborated_nominal_head(world,source,record,address,part,head,at)
                            if corroboration is not None:
                                candidate,evidence,hypothesis=corroboration
                                yield row(candidate,tuple(dict.fromkeys((*deps,*evidence))),
                                          'active_context_corroborated_nominal_head',source,address,trace,True,
                                          {'head_hypothesis':hypothesis,'lexical_refs':lesson_refs(world,candidate)})
            # An independently understood sibling can be wrapped in a
            # non-occurrence qualifier even though its matrix remains open.
            # Use the same exact positive addresses as action registration.
            if reference_preferred and not unresolved(part) and not free_vars(part) and constraints(world,part) and not any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(part)):
                yield row(part,deps,'active_preferred_concept_reference',source,address,trace,True)
                continue
            if not isinstance(part,Atom) or part.predicate not in world.seed['frames']:continue
            spec=world.seed['frames'][part.predicate];roles=dict(part.roles)
            # The frame must be explicit; uncertainty can be in a native
            # nominal role, not its truth force or an unbound participant.
            if free_vars(part) or not constraints(world,part):continue
            if any(a.predicate=='qualified' and dict(a.roles).get('occurrence') for a in atoms(part)):continue
            typed=role_types(spec)
            # A native descriptive address can be anchored to a provisional
            # individual as well as a kind. Its explicit contract licenses
            # retaining the operand, not grounding that individual or running
            # the frame. Keep the exact source scope and argument structure.
            if not refined and not any(isinstance(v,Atom) and (
                    (contract(world,v) or is_pending(v)) and conceptual_operand(world,v)
                    or (contract(world,v) or {}).get('concept_operand')) for v in roles.values()):continue
            if any(unresolved(v) and (typed.get(k) in {'meaning','reference'} or not isinstance(v,Atom) or not contract(world,v) and v.predicate!='unresolved_nominal') for k,v in roles.items()):continue
            state,proof,_=description_report(world,part,at)
            deps=tuple(dict.fromkeys((*deps,*proof)))
            if state is None or refined and state is True:
                yield row(part,deps,'active_refined_role_description' if refined else 'active_open_role_description',source,address,trace,reference_preferred)
            if not reference_preferred and not refined and not occurrence_guards_at(world,source,record,address):
                named=exact_named_concept_role(world,part,at)
                if named is not None:
                    literal,evidence=named
                    yield row(literal,tuple(dict.fromkeys((*deps,*evidence))),
                              'active_exact_named_role',source,address,trace,False)
                measured=measured_property_name(world,part,at)
                if measured is not None:
                    literal,evidence=measured
                    if not measured_name_disputed(world,literal,part,at):
                        yield row(literal,tuple(dict.fromkeys((*deps,*evidence))),
                                  'active_measured_property_name',source,address,trace,False)
            if state is not False:
                for term in description_operands(world,part):
                    values=dict(term.roles)
                    for key in (contract(world,term) or {}).get('describes_roles',()):
                        body=values.get(key)
                        if isinstance(body,(Atom,Form)) and not free_vars(body) and constraints(world,body):
                            yield row(atom('described_part',content=body,context=part),deps,'active_owned_role_description',source,address,trace,reference_preferred)

def preferred_taxonomy_rows(world,rows,graph,at):
    """Compose usable category links only inside the owned reading view.

    Preferred nominal interpretation and an introduced participant's owned
    whole-noun description are not new independent type facts. Their ancestry
    may nevertheless answer a question using the same premises as the direct
    category answer. Keep every source occurrence and trace on that path;
    never feed these edges back into lexical or model discovery.
    """
    from .world import Gap
    from .concepts import _concept_reference_denied
    edges={subject:[(parent,(deps,) if isinstance(deps,str) else deps,())
                    for parent,deps in parents] for subject,parents in graph.items()}
    owned=[]
    for item in rows:
        node,deps,rule=item[:3]
        if len(item)!=4 or not isinstance(node,Atom) or node.predicate!='isa':continue
        fields=dict(node.roles);subject=fields.get('subject');parent=fields.get('kind')
        owner=item[3]
        declared_individual=(isinstance(subject,Ref) and subject.sort=='entity'
                             and bool(owner.get('declared_nominal')))
        if (not isinstance(subject,Ref) or subject.sort!='kind' and not declared_individual
                or not isinstance(parent,Ref) or parent.sort!='kind' or subject==parent):continue
        if owner.get('context_guard') is not None:continue
        if _concept_reference_denied(world,subject,parent.name):continue
        receipt={**owner,'rule':rule}
        edges.setdefault(subject,[]).append((parent,tuple(deps),(receipt,)))
        owned.append(subject)
    if not owned:return
    for subject in sorted(edges,key=lambda value:(value.sort,value.name)):
        seen={subject};queue=[(subject,(),())]
        for current,dependencies,owners in queue:
            for parent,local_deps,local_owners in edges.get(current,()):
                if parent in seen:continue
                if ((owners or local_owners) and
                        (_concept_reference_denied(world,current,parent.name)
                         or _concept_reference_denied(world,subject,parent.name))):continue
                seen.add(parent)
                if len(seen)>512:raise Gap('taxonomy_budget')
                combined=tuple(dict.fromkeys((*dependencies,*local_deps)))
                chain=(*owners,*(owner for owner in local_owners if owner not in owners))
                queue.append((parent,combined,chain))
                if not chain:continue
                origin=chain[0]
                yield atom('isa',subject=subject,kind=parent),combined,'active_owned_taxonomy_transitivity',{
                    'source':origin['source'],'address':origin['address'],'trace':origin['trace'],
                    'reference_preferred':True,'premise_owners':chain}


def positive_open_attachments(node):
    """Inspect positive source-owned attachments, without promoting scoped operands."""
    if isinstance(node,Atom):
        roles=dict(node.roles)
        if node.predicate=='qualified' and set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            yield from positive_open_attachments(roles['content'])
        elif node.predicate=='unresolved_fragment' and roles.get('reason') in {'association_member','counted_nominal_attachment','classified_nominal_attachment'}:
            yield node
    elif isinstance(node,Form) and node.op=='and':
        for child in node.args:yield from positive_open_attachments(child)


def scoped_projections(node):
    """Keep force while selecting a directive's independently requested act."""
    if isinstance(node,Form) and node.op=='request' and isinstance(node.args[0],Form) and node.args[0].op in {'purpose','until'}:
        return [Form('request',(node.args[0].args[0],))]
    return []


def request_content_operand(node):
    """One main requested act; a purpose/until envelope is not a second act."""
    if not (isinstance(node,Form) and node.op=='request' and len(node.args)==1):return None
    body=node.args[0]
    if isinstance(body,Form) and body.op in {'purpose','until'}:body=body.args[0]
    return body if isinstance(body,(Atom,Form)) else None


def turn_speaker(world,trace):
    """The turn speaker owning this retained source, else its situation id.

    Speaker identity comes from the source envelope recorded for the exact
    input, never from the latest turn or from a role expectation.
    """
    origin=getattr(world,'prose_sources',{}).get(world.traces[trace].input_id,{}) if trace in world.traces else {}
    label=origin.get('speaker')
    if label:
        matches=[entity.ref for entity in world.entities.values()
                 if entity.label==label.casefold() and entity.display is not None
                 and not entity.provisional and world.reference_visible(entity.ref)]
        if len(matches)==1:return matches[0]
    return Ref(trace,'situation')

def conditional_guard_rows(rows):
    """Expose an IF guard's exact non-occurrence Boolean content.

    Adapter qualification without attributes adds no condition of its own.
    Keep the original root and a separately attributed derived projection.
    Other force, binders, occurrences and qualified attributes are opaque.
    """
    def content(node):
        if isinstance(node,Atom) and node.predicate=='qualified':
            fields=dict(node.roles)
            if set(fields)=={'content','occurrence'} and fields['occurrence'] is False:
                return content(fields['content'])
        if isinstance(node,Form) and node.var is None and node.op in {'and','or'}:
            return Form(node.op,tuple(content(child) for child in node.args))
        return node
    for row in rows:
        yield row
        node=row[0]
        if not isinstance(node,Form) or node.op!='if' or node.var is not None or len(node.args)!=2:continue
        guard=content(node.args[0])
        if guard==node.args[0]:continue
        ownership=dict(row[3]) if len(row)==4 else {}
        ownership['original_condition']=encode(node.args[0])
        yield Form('if',(guard,node.args[1])),row[1],'conditional_nonoccurrence_guard',ownership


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
    steps-={e.step for e in world.events}
    steps-={world.traces[e.introduction].step for e in world.entities.values()}
    steps-={step for rows in (*world.history.values(),*world.invalidations.values()) for step,*_ in rows}
    steps-={world.traces[t].step for t in world.claims if 'source_only_learning' not in world.traces[t].interpretation}
    steps-={g['step'] for g in world.gaps if 'source_only_learning' not in getattr(world.traces.get(g['detail'].get('retained_trace')),'interpretation',())}
    return steps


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
    from .relational import description_report
    from .language import unresolved
    from .reasoning import free_vars
    from .grounding import atoms
    head=label.casefold()
    if head not in world.seed['kinds']:
        spec=shape(world.seed,head)
        if spec:head=spec['head']
    kind=Ref(head,'kind')
    # A known process/event head provides a semantic type constraint. An
    # unknown arbitrary label cannot distinguish a thing from its situation.
    if not any(world.compatibility(kind,k) is True for k in ('process','event')):return []
    rows=[]
    gaps=[g for g in world.gaps if g['step']==world.step-1]
    if gaps:
        # Do not fall back to a different admitted child of an incomplete
        # source. Only its independently audited open root is a candidate.
        for g in gaps:
            trace=g['detail'].get('retained_trace')
            category=open_situation(world,trace,world.step)
            if category and world.compatibility(kind,category) is True:
                rows.append((Ref(trace,'situation'),trace))
        return rows
    for trace,(node,_) in world.claims.items():
        t=world.traces[trace]
        if t.step!=world.step-1 or t.rule!='source_meaning' or trace in world.compositions:continue
        if unresolved(node) or free_vars(node) or description_report(world,node)[0] is not True:continue
        if isinstance(node,Form) and node.op=='generic':node=node.args[0]
        if not isinstance(node,Atom):continue
        category=world.seed.get('situation_categories',{}).get(node.predicate)
        if node.predicate=='happen':
            subject=dict(node.roles).get('subject')
            if isinstance(subject,Ref) and subject.sort=='kind':category=subject.name
        if not category or world.compatibility(kind,category) is not True:continue
        # Neither a known child of a named conditional nor a hypothetical
        # assertion is an actual occurrence. Preserve the projected identity.
        event=next((e for e in world.events if e.trace==trace),None)
        sid=event.id if event else Ref(trace,'situation')
        rows.append((sid,trace))
    # A late-resolved native root participates in reference resolution at
    # its evidence-availability step, not at its earlier ambiguous step.
    for trace,node,deps,ready in recovered_situations(world,world.step-1):
        if not isinstance(node,Atom):continue
        category=world.seed.get('situation_categories',{}).get(node.predicate)
        if ready==world.step-1 and category and world.compatibility(kind,category) is True:
            rows.append((Ref(trace,'situation'),trace))
    return rows


def situation_source(world,ref,at=None):
    """Return a licensed identity source, independently of truth of its content."""
    at=world.step if at is None else at
    if not isinstance(ref,Ref):return None
    if ref.sort=='event':
        trace=next((e.trace for e in world.events if e.id==ref and e.step<at),None)
    elif ref.sort=='situation':
        trace=ref.name
        if any(e.trace==trace and e.step<at for e in world.events):return None
    else:return None
    if (trace in world.claims and trace in world.traces and world.traces[trace].step<at
            and world.traces[trace].rule=='source_meaning' and trace not in world.compositions):return trace
    if ref.sort=='situation' and trace in world.traces and world.traces[trace].rule in {'retained_meaning','retained_binding'}:
        if open_situation(world,trace,at):return trace
        if any(tr==trace and ready<at for tr,_,_,ready in recovered_situations(world,at-1)):return trace
    return None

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
        node,description_mode=situation_content(node)
        if not e:mode=description_mode
        ids[tr]=sid
        out.append((atom('situation',id=sid,content=node,mode=mode),(tr,),'situation_identity'))
        if mode=='assertion' and tr in current_traces:
            out.append((atom('current_situation',id=sid),(tr,),'current_state_identity'))
        if e and e.elapsed_seconds is not None and e.delay_seconds is not None:
            prior=[p for p in world.events if p.step<=e.step and p.id!=e.id and p.step<e.step]
            if prior:out.append((atom('qualifier',id=sid,kind='time',value=Number(e.elapsed_seconds,'s')),(tr,prior[-1].trace),'event_clock'))
    for root,children in world.compositions.items():
        if world.traces[root].step>at:continue
        compiled=plan(*world.claims[root],owned=True)
        local={i:(ids[tr],(tr,)) for i,tr in enumerate(children)}
        out.extend((node,deps,rule) for node,deps,rule,_ in composed_situation_rows(root,compiled,local))
    for tr,node,deps,_ in recovered_situations(world,at,recovered):
        out.append((atom('situation',id=Ref(tr,'situation'),content=node,mode='assertion'),deps,'recovered_situation_identity'))
    out.extend(fixed_situation_roles(world,tuple(out)))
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
    if question=='what' and isinstance(content,Form) and content.op=='request' and len(content.args)==1:
        # The content of a retained directive is selectable as its own native
        # relation. A request is not a goal and its content is not asserted.
        return atom('request_content',owner=Var('@requester','entity'),
                    content=Var('answer','meaning'))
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


def facet_role_answer(world, query, *, active=False):
    """Use the same declared facet selector in the main view and its forks."""
    candidates=[]
    for role,selected in facet_role_queries(world,query):
        candidate=world.ask(selected)
        if (candidate['status'] in ({'supported','conflict'} if active else {'supported'})
                and candidate.get('premise_derivation_valid' if active else 'proof_verified')):
            candidates.append((role,candidate))
    if len(candidates)!=1:return None
    role,answer=candidates[0]
    answer['query_interpretation']={'kind':'native_facet_role','role':role,
        'literal_query':encode(query),'selected_query':answer['query'],
        'selection':'unique_supported_declared_role'}
    return answer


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


def owned_nominal_answer(world, query):
    """Select an exact retained nominal in a natural query, not its guessed head.

    Preferred source occurrences cannot license general lexical attestation.
    The ordinary question nevertheless needs access to their exact identity.
    Reuse the current positive occurrence and normal proof, retaining the
    literal pending operand and its owner. Never turn a nominal into a fact.
    """
    from .nominals import pending_semantic_roles
    from .reasoning import match
    attention=getattr(world,'active_attention',None)
    if (not getattr(world,'active_reading',False) or world.chronological
            or attention is None or not isinstance(query,Atom)):return None
    fields=dict(query.roles);wrapped=query.predicate=='situation'
    if wrapped:
        if (set(fields)!={'content','id','mode'} or not isinstance(fields['id'],Var)
                or not isinstance(fields['mode'],Var)):return None
        core=fields['content']
    else:core=query
    if not isinstance(core,Atom):return None
    roles=dict(core.roles);operand=roles.get('subject')
    pending=pending_semantic_roles(operand)
    if pending is None:return None
    identity=dict(pending)['identity']
    selected_core=atom(core.predicate,**{**roles,'subject':identity})
    selected=atom('situation',**{**fields,'content':selected_core}) if wrapped else selected_core
    sources=tuple(attention.concept_index.get(identity.name,()))
    if len(sources)>128:return None
    owners=[]
    # A positive, current, exact subject must already participate in this
    # operator. Evidence from a guessed head, embedded reference, opaque
    # alternative or enclosing descriptive context is insufficient.
    for source in sources:
        record=world.active_roots.get(source)
        for address,part,deps,preferred,scope in active_constituents(world,source,record):
            if (scope is not None or not isinstance(part,Atom)
                    or part.predicate!=core.predicate
                    or dict(part.roles).get('subject')!=identity
                    or match(selected_core,part) is None):continue
            owners.append((source,address,deps,record))
            if len(owners)>128:return None
    if not owners:return None
    answer=world.ask(selected)
    if (answer.get('status') not in {'supported','conflict'}
            or not answer.get('premise_derivation_valid')
            or answer.get('dependency_conflicts')
            or answer.get('dependency_check_complete') is False):return None
    # The selected proof must actually use at least one of the occurrences
    # that licensed the identity. A coincidental same-label answer is not
    # authority to reinterpret this question.
    used=set(answer.get('trace',{}))
    receipts=[{'source':source,'address':address,'dependencies':list(deps),
               'source_owner':encode(context_owner_root(record))}
              for source,address,deps,record in owners if set(deps)<=used]
    if not receipts:return None
    answer['query_interpretation']={'kind':'owned_exact_nominal',
        'literal_query':encode(query),'selected_query':answer['query'],
        'selection':'exact_current_positive_nominal_occurrence','owners':receipts}
    return answer


def owned_inflection_answer(world, query):
    """Keep an attested inflection's complete owner in a natural question.

    Later singular teaching may change the query operand while its earlier
    source remains an opaque plural. The existing native hypothesis can
    answer that question only under both of its retained guards; this does
    not establish equality or project a scoped source as an unscoped fact.
    """
    from .reasoning import free_vars,match
    attention=getattr(world,'active_attention',None)
    if (not getattr(world,'active_reading',False) or world.chronological or attention is None
            or not isinstance(query,Atom)):return None
    selecting=bool(free_vars(query))
    if selecting:
        # A selector leaves an existing typed role open. It cannot invent an
        # operator or exchange a numeric role for an arbitrary participant.
        from .native_contracts import operator_shape,builtin_literal_problem
        if not operator_shape(world,query)['valid'] or builtin_literal_problem(query):return None
    keys=[]
    for key,target in attention.targets.items():
        if (target['kind']!='native_inflection' or target.get('scope') is not None
                or target.get('context_guard')!=target['fragment']):continue
        if not attention._source_current(world,*key):continue
        keys.append(key)
        if len(keys)>128:
            return {'status':'unknown','query':encode(query),'native_complete':False,
                'query_interpretation':{'kind':'owned_nominal_inflection',
                    'selection':'incomplete_owned_search','resolution_status':'exhausted','limit':128}}
    candidates={}
    for projected,_,rule,owner in attention.projections(world,world.step,ownership=True,keys=keys):
        if rule!='active_attested_inflection':continue
        core=projected;contexts=[]
        while isinstance(core,Atom) and core.predicate=='described_part':
            fields=dict(core.roles);contexts.append(fields['context']);core=fields['content']
        if len(contexts)!=2:continue
        if (match(query,core) is None if selecting else core!=query):continue
        hypothesis=contexts[-1]
        if (not isinstance(hypothesis,Atom) or hypothesis.predicate!='unresolved_fragment'
                or dict(hypothesis.roles).get('reason')!='nominal_inflection_hypothesis'):continue
        # The selector remains inside the same two complete owners as the
        # literal answer. Matching chooses a route, not a projected fact or
        # new nominal identity; normal reasoning supplies every binding.
        selected=query
        for context in reversed(contexts):selected=atom('described_part',content=selected,context=context)
        candidate=candidates.setdefault(semantic_key(selected),{'query':selected,'owners':[]})
        receipt={**owner,'contexts':[encode(context) for context in contexts]}
        if receipt not in candidate['owners']:candidate['owners'].append(receipt)
    if len(candidates)!=1:return None
    candidate=next(iter(candidates.values()));answer=world.ask(candidate['query'])
    if answer.get('status') not in {'supported','conflict'} or not answer.get('premise_derivation_valid'):return None
    answer['query_interpretation']={'kind':'owned_nominal_inflection',
        'literal_query':encode(query),'selected_query':answer['query'],
        'selection':'current_source_owned_inflection','owners':candidate['owners']}
    return answer



def _duplicate_nominal_classification(query):
    """Recognize only the constructor's whole-label/pending-label pair."""
    from .nominals import pending_semantic_roles
    if not isinstance(query,Form) or query.op!='and' or len(query.args)!=2:return None
    a,b=query.args
    if not (isinstance(a,Atom) and isinstance(b,Atom) and a.predicate==b.predicate=='isa'):return None
    for literal,pending in ((a,b),(b,a)):
        fields=dict(literal.roles);other=dict(pending.roles)
        if set(fields)!=set(other) or set(fields)!={'subject','kind'}:continue
        roles=pending_semantic_roles(other['kind'])
        if (roles is not None and isinstance(fields['kind'],Ref) and fields['kind'].sort=='kind'
                and dict(roles)['identity']==fields['kind'] and fields['subject']==other['subject']):
            return literal,roles
    return None


def owned_context_query_targets(world,query,roots,provenance,at,*,limit=2048):
    """Select a contextual partial using *existing* scoped native projections.

    Do not unwrap a context into a fact, guess a scope, or traverse opaque
    nodes. The exact opener remains the scope of the separately answered
    query. A present kind-role selector can ask for the described role, not
    a situated occurrence. This is a bounded access path, not a new rule.
    """
    from .reasoning import match,free_vars
    from .model import decode
    if (not getattr(world,'active_reading',False) or world.chronological
            or at!=world.step):return [],True
    pattern=query;relation='context_qualified_not_unconditional'
    # A question constructor can retain the whole nominal label and a second
    # pending description of that *same* label. The first conjunct is a
    # useful partial target, not a replacement for the literal conjunction.
    # No head substitution, arbitrary conjunct dropping or modifier closure.
    nominal_pair=_duplicate_nominal_classification(query)
    if nominal_pair is not None:
        pattern=nominal_pair[0];relation='context_qualified_exact_nominal_not_unconditional'
    if not isinstance(pattern,Atom):return [],True
    if pattern.predicate=='situation':
        fields=dict(pattern.roles)
        if (set(fields)!={'content','id','mode'} or not isinstance(fields['id'],Var)
                or not isinstance(fields['mode'],Var) or fields['mode'].sort!='text'):return [],True
        pattern=fields['content']
        if (not isinstance(pattern,Atom) or pattern.predicate not in world.seed['frames']
                or not any(isinstance(v,Var) and v.name=='answer' for _,v in pattern.roles)):
            return [],True
        owner=dict(pattern.roles).get('subject')
        if not isinstance(owner,Ref) or owner.sort!='kind':return [],True
        relation='context_qualified_role_not_occurrence'
    # Cardinal consequences have their own guarded selection contract;
    # do not let this descriptive route enter its threshold promotion path.
    if pattern.predicate in {'count','count_bound'}:return [],True
    if pattern.predicate not in {'isa','state',*world.seed['frames'],*world.seed['relations']}:
        return [],True
    owner=dict(pattern.roles).get('subject')
    # A quantity interval is owned by its property's native bearer, not
    # by a fictitious top-level subject slot.
    if pattern.predicate=='property_interval':
        prop=dict(pattern.roles).get('property')
        if isinstance(prop,Atom) and prop.predicate=='property_of':owner=dict(prop.roles).get('subject')
    if not isinstance(owner,Ref) or owner.sort not in {'kind','entity'}:return [],True
    # Use only the native contextual-description projections with their
    # original canonical opener. Later documents may have identical-looking
    # descriptions but different owners. Do not merge those scopes.
    if len(roots)>limit:return [],False
    positive={};negative=set();scopes={};attention=getattr(world,'active_attention',None)
    for row in roots:
        node=row.node;p=provenance[row.id]
        outer_negative=isinstance(node,Form) and node.op=='not' and len(node.args)==1
        if outer_negative:node=node.args[0]
        if not isinstance(node,Atom) or node.predicate!='described_part':continue
        fields=dict(node.roles)
        if set(fields)!={'content','context'}:continue
        content=fields['content'];context=fields['context']
        inner_negative=isinstance(content,Form) and content.op=='not' and len(content.args)==1
        if outer_negative and inner_negative:continue
        term=content.args[0] if inner_negative else content
        if nominal_pair is not None and (inner_negative or outer_negative):
            # A denial of the same compound carries the same two obligations
            # at different source offsets. Do not offer a disputed partial;
            # this does not assert the logical negation of either conjunct.
            if _duplicate_nominal_classification(term)==nominal_pair:
                negative.add((context,semantic_key(pattern)));continue
        if not isinstance(term,Atom) or match(pattern,term) is None:continue
        key=(context,semantic_key(term))
        # Any admitted projection of an opposing scoped meaning is relevant.
        # Only the exact positive descriptive projection opens this route.
        if inner_negative or outer_negative:
            negative.add(key);continue
        if p['rule']=='active_owned_relation_hypothesis':
            # Only an existing, current, singly guarded native relation is
            # accessible here. Competing branches, contextual nesting and
            # restricted owners keep their original specialized routes.
            # A projection is a conditional description, never independent
            # evidence for its guessed relation or any type prerequisite.
            # A single direct role selector on a fixed owner is safe in
            # the same envelope; bindings still belong to the partial only.
            variables=free_vars(pattern)
            if (attention is None or variables and (len(variables)!=1 or
                    not any(value in variables for role,value in pattern.roles if role!='subject'))):continue
            ownership=p.get('ownership',{});source=ownership.get('source')
            path=tuple(ownership.get('address',()));target=attention.targets.get((source,path),{})
            result=attention.results.get((source,path),{})
            if (target.get('kind')!='native_relation' or target.get('scope') is not None
                    or target.get('fragment')!=context or target.get('context_guard')!=context
                    or decode(ownership.get('context_guard'))!=context
                    or len(result.get('branches',()))!=1 or (source,path) in attention.pending
                    or not attention._source_current(world,source,path)):continue
            record=world.active_roots.get(source,{})
            try:
                if native_at(record['root'],path)!=context:continue
            except (KeyError,IndexError,TypeError):continue
            positive[key]='owned_relation_hypothesis_not_asserted';continue
        if p['rule']=='active_nominal_head_hypothesis':
            # The source-owned nominal head is already projected by the
            # native description view. Expose it under the identical pending
            # operand, not as independent classification evidence.
            if free_vars(pattern):continue
            ownership=p.get('ownership',{});source=ownership.get('source')
            path=tuple(ownership.get('address',()))
            if decode(ownership.get('context_guard'))!=context:continue
            try:
                if native_at(world.active_roots[source]['root'],path)!=context:continue
            except (KeyError,IndexError,TypeError):continue
            positive[key]='owned_relation_hypothesis_not_asserted';continue
        if p['rule']!='active_scoped_context_description':continue
        source=p.get('ownership',{}).get('source')
        if source not in scopes:
            record=world.active_roots.get(source,{})
            root=record.get('root');anchor=None
            if isinstance(root,Atom) and root.predicate=='unresolved_fragment':
                slots=dict(root.roles)
                if slots.get('reason')=='descriptive_context_open':
                    anchor=world.active_roots.get(slots.get('context_source',source))
            scopes[source]=context_owner_root(anchor) if anchor else None
        if context!=scopes[source]:continue
        positive.setdefault(key,relation)
    # The scoped reasoner treats a described negative as a scoped meaning.
    # Challenge a conflicting exact positive here rather than offering it as
    # a useful partial. For a selector, conservatively withhold that context
    # if any selected binding is directly disputed.
    disputed={context for context,key in positive if (context,key) in negative}
    candidates={}
    for context,key in positive:
        if context in disputed:continue
        target=atom('described_part',content=pattern,context=context)
        candidates[target]=positive[(context,key)]
        if len(candidates)>8:break
    return list(candidates.items()),len(candidates)<=8


def owned_guarded_interval_target(world,goal,roots,provenance,index,at,*,limit=2048):
    """Select a reported range without using a guessed value in arithmetic.

    Reuse the same source guard and numeric consistency checks as the
    existing native interval and descriptive question paths. The temporary
    index is only for compatibility checks, never an input to the reasoner.
    """
    from .model import Root
    from .relational import owned_interval_target
    if index is None or len(roots)>limit or not isinstance(goal,Atom) or goal.predicate!='computation_value':return None
    fields=dict(goal.roles);operand=fields.get('expression')
    if not isinstance(fields.get('value'),Var) or not isinstance(operand,Atom) or operand.predicate!='property_of':return None
    possible={}
    for row in roots:
        n=row.node
        if not isinstance(n,Atom) or n.predicate!='described_part':continue
        body=dict(n.roles).get('content')
        if not isinstance(body,Atom) or body.predicate!='property_interval' or dict(body.roles).get('property')!=operand:continue
        if provenance[row.id]['rule']!='active_owned_relation_hypothesis':continue
        possible.setdefault(body,[]).append(row)
        if len(possible)>8:return None
    selected={};compatibility=list(index.get(operand,()))
    for body,rows in possible.items():
        targets,complete=owned_context_query_targets(world,body,roots,provenance,at,limit=limit)
        if not complete:return None
        for target,relation in targets:
            if relation!='owned_relation_hypothesis_not_asserted':continue
            row=next((r for r in rows if r.node==target),None)
            if row is None:continue
            selected[target]=body
            compatibility.append(Root(row.id,row.source,row.sentence,body,row.authority))
    if len(selected)!=1:return None
    target,body=next(iter(selected.items()))
    if owned_interval_target(world,goal,{operand:compatibility})!=body:return None
    return target


def owned_open_role_answer(world, query):
    return _owned_role_answer(world,query)


def owned_native_role_answer(world, query):
    return _owned_role_answer(world,query,native_frame=True)


def owned_existential_role_answer(world,query,*,limit=2048):
    """Select a source's existential role description without naming a witness.

    A role question can request the description of an unspecified participant.
    Its answer is the original binder domain, qualified by the complete native
    source proposition that was actually proved. It is never a substitution of
    that domain for the participant in the action, nor a new entity or premise.
    Only positive participant/restrictor paths of existing source projections
    are accessible. A requested past envelope must match the source's exact
    temporal coordinate; modal, negative and attributed scopes stay opaque.
    """
    from .reasoning import free_vars
    from .native_contracts import operator_shape
    from .relational import contract
    from .grounding import constraints
    if not getattr(world,'active_reading',False) or world.chronological:return None
    pattern=query;query_scopes=[]
    while isinstance(pattern,Form) and pattern.op=='past' and len(pattern.args)==1 and pattern.var is None:
        query_scopes.append(pattern.op);pattern=pattern.args[0]
    if isinstance(pattern,Atom) and pattern.predicate=='situation':
        fields=dict(pattern.roles)
        if (set(fields)!={'content','id','mode'} or not isinstance(fields['id'],Var)
                or not isinstance(fields['mode'],Var)):return None
        pattern=fields['content']
    while isinstance(pattern,Form) and pattern.op=='past' and len(pattern.args)==1 and pattern.var is None:
        query_scopes.append(pattern.op);pattern=pattern.args[0]
    query_scopes=tuple(query_scopes)
    if (not isinstance(pattern,Atom) or pattern.predicate not in world.seed['frames']
            or not operator_shape(world,pattern)['valid']):return None
    requested=dict(pattern.roles)
    answer_roles=[role for role,value in pattern.roles if isinstance(value,Var) and value.name=='answer']
    if len(answer_roles)!=1 or free_vars(pattern)!={requested[answer_roles[0]]}:return None
    selected_role=answer_roles[0]
    roots,provenance=world.projected()
    if len(roots)>limit:return None
    def walk(node,path=(),wrappers=(),scopes=(),depth=0):
        if depth>24:return
        if isinstance(node,Form):
            if node.op=='exists' and isinstance(node.var,Var) and node.domain is not None:
                yield from walk(node.args[0],(*path,0),(*wrappers,node),scopes,depth+1)
            elif node.op=='past' and node.var is None and len(node.args)==1:
                # Traverse only a requested coordinate. Preserve the actual
                # order of past and existential wrappers in the proof query;
                # the result is a domain description, never a named witness
                # whose identity is assumed constant across time.
                extended=(*scopes,node.op)
                if query_scopes[:len(extended)]==extended:
                    yield from walk(node.args[0],(*path,0),(*wrappers,node),extended,depth+1)
            elif node.op in {'and','contrast','generic'}:
                for index,child in enumerate(node.args):
                    yield from walk(child,(*path,index),wrappers,scopes,depth+1)
            return
        if not isinstance(node,Atom):return
        fields=dict(node.roles)
        if node.predicate==pattern.predicate:
            bound=fields.get(selected_role)
            binder=next((item for item in reversed(wrappers) if item.op=='exists' and item.var==bound),None)
            if (scopes==query_scopes and binder is not None and not free_vars(binder.domain)
                    and all(role in fields and semantic_key(value)==semantic_key(fields[role])
                            for role,value in requested.items() if role!=selected_role)):
                selected=node
                for item in reversed(wrappers):selected=Form(item.op,(selected,),item.var,item.domain)
                if not free_vars(selected) and constraints(world,selected):
                    yield path,binder.domain,selected
        if node.predicate=='described_part':
            context=fields.get('context')
            if (isinstance(context,Form) and context.op not in {'and','contrast','generic','exists'}
                    and not (context.op=='past' and scopes==query_scopes and bool(scopes))
                    or isinstance(context,Atom) and context.predicate in
                       {'modal_unspecified','quotation','intended','described','function','goal',*CONTENT_ATTITUDES}):
                return
            if isinstance(context,Atom) and context.predicate=='qualified' and dict(context.roles).get('occurrence') is not False:return
            yield from walk(fields.get('content'),(*path,'content'),wrappers,scopes,depth+1)
            return
        if node.predicate=='qualified':
            if fields.get('occurrence') is False:
                yield from walk(fields.get('content'),(*path,'content'),wrappers,scopes,depth+1)
            return
        # Native descriptor contracts identify their meaning and bearer
        # slots. Never treat an arbitrary Atom's content as an assertion.
        relation=contract(world,node) or {}
        for role in relation.get('describes_roles',()):
            yield from walk(fields.get(role),(*path,role),wrappers,scopes,depth+1)
        participant_roles=[role for role,kind in relation.get('roles',{}).items()
                           if kind in {'entity','agent','person','physical','place','object','container'}]
        if node.predicate in world.seed['frames']:
            from .transitions import role_types
            participant_roles.extend(role for role,kind in role_types(world.seed['frames'][node.predicate]).items()
                                     if kind not in {'meaning','reference','quantity'} and not kind.startswith('sort:'))
        elif node.predicate=='unresolved_action':
            participant_roles.extend(role for role in fields if role not in {'surface','content'})
        elif node.predicate=='marked_argument':participant_roles.append('value')
        if relation.get('member_domain'):
            members=fields.get(relation['member_domain'])
            if isinstance(members,Form) and members.op==relation.get('member_operator','and'):
                for index,member in enumerate(members.args):
                    if isinstance(member,Atom) and member.predicate=='member':
                        yield from walk(dict(member.roles).get('subject'),(*path,relation['member_domain'],index,'subject'),wrappers,scopes,depth+1)
        for role in dict.fromkeys(participant_roles):
            yield from walk(fields.get(role),(*path,role),wrappers,scopes,depth+1)
    candidates={}
    for root in roots:
        receipt=provenance[root.id];owner=receipt.get('ownership',{})
        source=owner.get('source');record=world.active_roots.get(source)
        if record is None or record.get('trace') not in world.traces:continue
        if record.get('occurrence') or world.traces[record['trace']].step>world.step:continue
        for path,domain,selected in walk(root.node):
            # Prefer the source's original pending description to a later
            # lexical projection of the same occurrence. Both remain usable
            # evidence, but neither may erase the original domain obligation.
            identity=dict(domain.roles).get('identity') if isinstance(domain,Atom) and domain.predicate=='unresolved_nominal' else domain
            key=(source,tuple(owner.get('address',())),path,semantic_key(identity))
            item={'root':root.node,'domain':domain,'selected':selected,'source':source,
                  'address':tuple(owner.get('address',())),'role_address':path,
                  'source_owner':context_owner_root(record),'rule':receipt['rule']}
            if key not in candidates or candidates[key]['rule']=='source_lexical_interpretation':candidates[key]=item
            if len(candidates)>8:return None
    supported=[]
    for item in candidates.values():
        answer=world.ask(item['root'])
        if (answer.get('status')!='supported' or not answer.get('premise_derivation_valid')
                or answer.get('dependency_conflicts') or answer.get('dependency_check_complete') is False):continue
        # The proof must consume this current source, not an equal-looking
        # proposition from a different owner or a detached lexical guess.
        record=world.active_roots[item['source']]
        if not any(trace.get('input')==item['source'] for trace in answer.get('trace',{}).values()):continue
        supported.append((item,answer))
    if not supported:return None
    proved=tuple(dict.fromkeys(item['root'] for item,_ in supported))
    proof_query=proved[0] if len(proved)==1 else Form('and',proved)
    answer=supported[0][1] if len(proved)==1 else world.ask(proof_query)
    if (answer.get('status')!='supported' or not answer.get('premise_derivation_valid')
            or answer.get('dependency_conflicts') or answer.get('dependency_check_complete') is False):return None
    bindings=[];binding_results=[];owners=[]
    for item,proof in supported:
        binding={'answer':encode(item['domain'])}
        if binding not in bindings:bindings.append(binding)
        binding_results.append({'binding':binding,'status':'supported',
            'projection':proof.get('projection',{}),'trace':proof.get('trace',{}),
            'positive_roots':list(proof.get('projection',{})),'negative_roots':[],
            'query':proof['query'],'binding_semantics':'existential_domain_not_witness'})
        owners.append({'source':item['source'],'address':item['address'],
            'role_address':(*item['role_address'],selected_role),'source_owner':encode(item['source_owner']),
            'domain':encode(item['domain']),'scoped_role_query':encode(item['selected']),
            'proof_query':proof['query']})
    from .language import unresolved
    domain_open=any(unresolved(item['domain']) for item,_ in supported)
    return {**answer,'bindings':bindings,'binding_results':binding_results,
        'query_open':domain_open or unresolved(proof_query),
        'native_complete':answer.get('native_complete',False) and not domain_open,
        'query_interpretation':{'kind':'owned_existential_role_description',
            'literal_query':encode(query),'selected_query':answer['query'],'role':selected_role,
            'binding_semantics':'existential_domain_not_witness',
            'selection':'current_source_owned_scoped_existential','owners':owners}}


def _owned_role_answer(world, query, *, native_frame=False):
    """Adapt a sparse role selection inside an explicit current source owner.

    Typed matching stays exact for every requested slot. Omitted slots use
    typed selections over the complete retained core, and its actual context
    remains the answered query. This is query access, never a new projected
    fact or a change to structural unification.
    """
    from .concepts import open_description_parts
    from .reasoning import free_vars,match
    attention=getattr(world,'active_attention',None)
    if (not getattr(world,'active_reading',False) or world.chronological or attention is None
            or not isinstance(query,Atom)):return None
    requested=dict(query.roles)
    kind='owned_native_role_selection' if native_frame else 'owned_open_role_selection'
    if native_frame:
        # Natural present-tense role questions already carry the typed native
        # frame selected by the ordinary decoder. Keep that learned meaning;
        # only its current owned context is supplied here.
        if (query.predicate!='situation' or set(requested)!={'content','id','mode'}
                or not all(isinstance(requested[k],Var) for k in ('id','mode'))):return None
        content=requested['content'];context=None
        from .native_contracts import operator_shape
        if (not isinstance(content,Atom) or content.predicate not in world.seed['frames']
                or not operator_shape(world,content)['valid']
                or not any(isinstance(value,Var) and value.name=='answer' for _,value in content.roles)):return None
        keys_to_scan=(key for key,target in attention.targets.items()
                      if target['kind']=='native_consequence' and target.get('owned_native_trigger')
                      and target.get('context_guard') is not None)
    else:
        if query.predicate!='described_part' or set(requested)!={'content','context'}:return None
        content,context=requested['content'],requested['context']
        info=open_description_parts(content,variables=True)
        if (info is None or not isinstance(context,(Atom,Form)) or free_vars(context)
                or not any(isinstance(value,Var) for value in info[1].values())):return None
        keys_to_scan=attention.action_keys
    keys=[]
    current=getattr(world,'active_open_context',None)
    for key in keys_to_scan:
        target=attention.targets[key];record=world.active_roots.get(key[0])
        if record is None:continue
        scope=target.get('scope')
        if native_frame:
            if scope is not None and (not current or current['source']!=scope[0]):continue
            if scope is None and current:continue
            if not attention._source_current(world,*key):continue
            if target['fragment'].predicate==content.predicate:keys.append(key)
        elif (context==target.get('context_guard') or context==context_owner_root(record)
                or scope is not None and context==scope[1]):keys.append(key)
        if len(keys)>128:
            return {'status':'unknown','query':encode(query),'native_complete':False,
                'query_interpretation':{'kind':kind,
                    'selection':'incomplete_owned_search','resolution_status':'exhausted','limit':128}}
    if not keys:return None
    candidates={}
    for projected,_,_,owner in attention.projections(world,world.step,ownership=True,keys=keys):
        core=projected;contexts=[]
        while isinstance(core,Atom) and core.predicate=='described_part':
            fields=dict(core.roles);contexts.append(fields['context']);core=fields['content']
        if not contexts:continue
        if native_frame:
            if not isinstance(core,Atom) or core.predicate!=content.predicate:continue
        elif open_description_parts(core) is None:continue
        source=owner.get('source');record=world.active_roots.get(source)
        if record is None:continue
        # A transparent reference envelope can own the local interaction.
        # Only this exact current source, not an equal-looking foreign shell,
        # supplies that route. Semantic force remains in the selected query.
        if context is not None and context not in contexts and context!=context_owner_root(record):continue
        if match(content,core,projection=True) is None:continue
        fields=dict(content.roles);names={variable.name for variable in free_vars(query)}
        for role,value in core.roles:
            if role in fields:continue
            name='@owned_role:'+role
            while name in names:name+=':'
            names.add(name)
            fields[role]=Var(name,value.sort if isinstance(value,Ref) else 'meaning')
        completed=atom(core.predicate,**fields)
        for guard in reversed(contexts):completed=atom('described_part',content=completed,context=guard)
        key=semantic_key(completed)
        row=candidates.setdefault(key,{'query':completed,'owners':[]})
        receipt={'source':source,'address':owner.get('address',()),
                 'source_owner':encode(context_owner_root(record)),
                 'contexts':[encode(guard) for guard in contexts]}
        if receipt not in row['owners']:row['owners'].append(receipt)
    # Do not resolve a genuine choice between different local interactions by
    # taking the first matching source. Exact duplicate routes share a query.
    if len(candidates)!=1:return None
    candidate=next(iter(candidates.values()))
    answer=world.ask(candidate['query'])
    if answer.get('status') not in {'supported','conflict'} or not answer.get('premise_derivation_valid'):return None
    answer['query_interpretation']={'kind':kind,
        'literal_query':encode(query),'selected_query':answer['query'],
        'selection':'current_source_owned_complete_roles','owners':candidate['owners']}
    return answer


def replace_descriptive_address(node, address, replacement):
    """Replace one existing positive native occurrence, preserving its scope.

    Addresses are produced by descriptive_addresses (without links). No
    replacement through a negative, modal, attributed or alternative scope.
    """
    if not address:return replacement
    step,*tail=address
    if isinstance(node,Atom) and node.predicate=='qualified' and step=='content':
        roles=dict(node.roles)
        if set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
            return atom('qualified',content=replace_descriptive_address(roles['content'],tail,replacement),occurrence=False)
    if isinstance(node,Form) and node.op=='and' and type(step) is int and 0<=step<len(node.args):
        children=list(node.args);children[step]=replace_descriptive_address(children[step],tail,replacement)
        return Form('and',tuple(children))
    raise ValueError('native_descriptive_address')


def owned_count_answer(world, query, answer):
    """Access a count through current source-owned nominal interpretation.

    This adapts only a natural request. The native literal query remains
    exact. A broader total is not replaced by a restricted count; the
    lower bound remains a separate answer with its own guard and evidence.
    """
    from .concepts import attested_nominal_inflections
    from .model import decode
    if not isinstance(query,Atom) or query.predicate not in {'count','count_bound'}:return None
    fields=dict(query.roles);kind=fields.get('object')
    if not isinstance(kind,Ref) or kind.sort!='kind':return None
    # Do not replace a usable literal interpretation with a morphological
    # guess. All candidate identities must have current independent support.
    rows=attested_nominal_inflections(world,kind)
    candidates={row['candidate'] for row in rows}
    selection=query;basis=()
    if len(candidates)==1:
        candidate=next(iter(candidates));selection=atom(query.predicate,**{**fields,'object':candidate})
        trial=world.ask(selection)
        if trial['status']=='unknown' and trial.get('partial_consequences'):
            answer=trial;basis=tuple(row for row in rows if row['candidate']==candidate)
        else:selection=query
    if answer['status']=='unknown' and query.predicate=='count_bound' and answer.get('partial_search_complete'):
        partials=answer.get('partial_consequences',())
        # The already computed threshold is equivalent only inside its
        # complete source guards. Never select between competing envelopes.
        if len(partials)==1:
            candidate=partials[0];selected=decode(candidate['query'])
            core=selected
            while isinstance(core,Atom) and core.predicate=='described_part':core=dict(core.roles)['content']
            if core==selection:
                # Keep the proof-bearing partial receipt as the selected
                # conditional answer; this is not a bare threshold assertion.
                answer={**answer,**candidate,'status':'supported','query':candidate['query']}
                answer.pop('partial_consequences',None)
    if selection==query and answer.get('query')==encode(query):return None
    if basis:
        deps=tuple(dict.fromkeys(t for row in basis for t in row['dependencies']))
        receipts=world.explain_trace(deps)
        if answer['status']!='unknown':answer.setdefault('trace',{}).update(receipts)
        for partial in answer.get('partial_consequences',()):partial['trace'].update(receipts)
    return {**answer,'query_interpretation':{'kind':'owned_count_selection','literal_query':encode(query),
        'selected_query':answer['query'],'selection':'current_count_domain_with_original_guards',
        'identity_basis':encode(basis)}}
