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


def descriptive_addresses(node, address=(), *, links=False):
    """Exact native role/argument paths through positive descriptive scope.

    An address identifies an occurrence, not merely an equal semantic value.
    A modifier, quantified body, attitude, disjunction, or occurrence cannot
    be projected as an independent positive operand by this traversal.
    """
    if isinstance(node, Atom) and node.predicate == 'qualified':
        r=dict(node.roles)
        if set(r)=={'content','occurrence'} and r['occurrence'] is False:
            yield from descriptive_addresses(r['content'], (*address,'content'),links=links)
            return
    if isinstance(node, Form):
        if node.op in {'and','contrast'} or links and node.op in {'because','means','after'}:
            for i,child in enumerate(node.args):
                yield from descriptive_addresses(child, (*address,i),links=links)
            return
        if links and node.op in {'purpose','before'}:
            yield from descriptive_addresses(node.args[0], (*address,0),links=links)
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
        if node.op=='request' and isinstance(node.args[0],Form) and node.args[0].op in {'purpose','until'}:
            main=node.args[0].args[0]
            return [(Form('request',(main,)),False)] if not unresolved(main) else []
        if node.op in {'and','contrast','because','means','after'}:
            children=node.args if node.op in {'and','contrast'} else tuple(reversed(node.args))
            return [part for child in children for part in grounded_subtrees(child,occurrence)]
        if node.op in {'purpose','before'}:return grounded_subtrees(node.args[0],occurrence)
        if node.op=='or' and not occurrence:return [(p,False) for p in common_projections(node.args)]
    return []



<<<<<<< HEAD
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


=======
>>>>>>> 527c35ab (Simplify repo)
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
<<<<<<< HEAD
        node=_open_conditional_ownership(world,node,text)
=======
>>>>>>> 527c35ab (Simplify repo)
        # Reference alternatives are interpretations of a source, not an
        # explicit author assertion of a logical disjunction. Retain that
        # distinction and leave the original source available for refinement.
        if isinstance(node,Form) and node.op=='or' and any(
                d.get('kind')=='reference' and d.get('anticipatory_context')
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
        elif reason=='reference_alternatives_open':return
    def preferred_parts(node,address=(),local=False,dependencies=()):
        for path,part in descriptive_addresses(node,address):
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
                    and dict(part.roles).get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives'}):
                # A branch is usable in its own coherent working world. Its
                # original source path survives selection; a tie does not
                # discard independently usable positive siblings.
                choice=attention.interpretation_choice(source,path) if attention is not None else None
                if choice is not None:
                    child,branch,proof=choice
                    yield from preferred_parts(child,branch,True,
                        tuple(dict.fromkeys((*dependencies,*proof))))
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
        elif fields.get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives'}:
            attention=getattr(world,'active_attention',None)
            choice=attention.interpretation_choice(source,()) if attention is not None and at==world.step else None
            if choice is None:return None
            root,prefix,proof=choice;deps=tuple(dict.fromkeys((*deps,*proof)));preferred=True
        elif fields.get('reason') in {'descriptive_context_open','reference_alternatives_open'}:return None
    attention=getattr(world,'active_attention',None) if at==world.step else None
    if attention is not None:
        # A transparent reference wrapper may itself own a whole-clause
        # choice. Keep the chosen child's exact original address here too.
        if (isinstance(root,Atom) and root.predicate=='unresolved_fragment'
                and dict(root.roles).get('reason') in {'native_clause_alternatives','native_choice','interpretation_alternatives'}):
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
            for component,dependencies,rule,path,preferred in active_situation_rows(world,source,record,part,address,deps,at,reference_preferred):
                if scope is None:
                    yield row(component,dependencies,rule,source,path,trace,preferred)
                else:
                    for context in dict.fromkeys((scope[1],record['root'])):
                        yield row(atom('described_part',content=component,context=context),dependencies,rule,source,path,trace,preferred)
            if scope is not None:
                # Project the original source as well as a locally refined
                # view. Neither escapes its context, and the refinement owns
                # the exact later evidence used in settlement.
                view=attention.evidence_world(world,scope) if attention is not None else world
                for value,dependencies in dict.fromkeys(((original,source_deps),(part,deps))):
                    if not free_vars(value) and constraints(view,value):
                        for context in dict.fromkeys((scope[1],record['root'])):
                            yield row(atom('described_part',content=value,context=context),dependencies,'active_scoped_context_description',source,address,trace,reference_preferred)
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
                from .nominals import shape
                from .relational import kind_evidence
                from .concepts import _concept_reference_denied
                fields=dict(part.roles);nominal=fields.get('kind')
                if is_pending(nominal):
                    slots=dict(nominal.roles);identity=slots['identity'];head=slots['head'];subject=fields.get('subject')
                    spec=shape(world.seed,identity.name)
                    if (spec and not spec['blocked'] and spec['head']==head.name
                            and isinstance(subject,Ref) and subject.sort=='kind'
                            and not _concept_reference_denied(world,identity,head.name)
                            and not _concept_reference_denied(world,subject,head.name)
                            and kind_evidence(world,identity,head.name,at)[0] is None
                            and kind_evidence(world,subject,head.name,at)[0] is not False):
                        for ref in dict.fromkeys((identity,subject)):
                            candidate=atom('isa',subject=ref,kind=head)
                            if constraints(world,candidate):
                                yield row(atom('described_part',content=candidate,context=nominal),deps,'active_nominal_head_hypothesis',source,(*address,'kind'),trace,True)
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
            if not refined and not any(isinstance(v,Atom) and (contract(world,v) or is_pending(v)) and conceptual_operand(world,v) for v in roles.values()):continue
            if any(unresolved(v) and (typed.get(k) in {'meaning','reference'} or not isinstance(v,Atom) or not contract(world,v) and v.predicate!='unresolved_nominal') for k,v in roles.items()):continue
            state,proof,_=description_report(world,part,at)
            deps=tuple(dict.fromkeys((*deps,*proof)))
            if state is None or refined and state is True:
                yield row(part,deps,'active_refined_role_description' if refined else 'active_open_role_description',source,address,trace,reference_preferred)
            if state is not False:
                for term in description_operands(world,part):
                    values=dict(term.roles)
                    for key in (contract(world,term) or {}).get('describes_roles',()):
                        body=values.get(key)
                        if isinstance(body,(Atom,Form)) and not free_vars(body) and constraints(world,body):
                            yield row(atom('described_part',content=body,context=part),deps,'active_owned_role_description',source,address,trace,reference_preferred)

<<<<<<< HEAD
def preferred_taxonomy_rows(world,rows,graph,at):
    """Compose usable category links only inside the owned reading view.

    Preferred nominal interpretation is not a new independent type fact.
    Its ancestry may nevertheless answer a question using the same premises
    as the direct category answer. Keep every source occurrence and trace on
    that path; never feed these edges back into lexical or model discovery.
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
        if (not isinstance(subject,Ref) or subject.sort!='kind'
                or not isinstance(parent,Ref) or parent.sort!='kind' or subject==parent):continue
        owner=item[3]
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


=======
>>>>>>> 527c35ab (Simplify repo)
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


def owned_inflection_answer(world, query):
    """Keep an attested inflection's complete owner in a natural question.

    Later singular teaching may change the query operand while its earlier
    source remains an opaque plural. The existing native hypothesis can
    answer that question only under both of its retained guards; this does
    not establish equality or project a scoped source as an unscoped fact.
    """
    from .reasoning import free_vars
    attention=getattr(world,'active_attention',None)
    if (not getattr(world,'active_reading',False) or world.chronological or attention is None
            or not isinstance(query,Atom) or free_vars(query)):return None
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
        if core!=query or len(contexts)!=2:continue
        hypothesis=contexts[-1]
        if (not isinstance(hypothesis,Atom) or hypothesis.predicate!='unresolved_fragment'
                or dict(hypothesis.roles).get('reason')!='nominal_inflection_hypothesis'):continue
        candidate=candidates.setdefault(semantic_key(projected),{'query':projected,'owners':[]})
        receipt={**owner,'contexts':[encode(context) for context in contexts]}
        if receipt not in candidate['owners']:candidate['owners'].append(receipt)
    if len(candidates)!=1:return None
    candidate=next(iter(candidates.values()));answer=world.ask(candidate['query'])
    if answer.get('status') not in {'supported','conflict'} or not answer.get('premise_derivation_valid'):return None
    answer['query_interpretation']={'kind':'owned_nominal_inflection',
        'literal_query':encode(query),'selected_query':answer['query'],
        'selection':'current_source_owned_inflection','owners':candidate['owners']}
    return answer


def owned_open_role_answer(world, query):
    return _owned_role_answer(world,query)


def owned_native_role_answer(world, query):
    return _owned_role_answer(world,query,native_frame=True)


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
