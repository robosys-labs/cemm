"""Bounded surface adapter for recursive situation modifiers and WH slots.
All children use the same Grounder and all answers are native graph joins.
"""
from copy import deepcopy
from datetime import date
import json
import re
from .model import Atom,Form,Ref,Var,Number,atom,decode,encode as encode_meaning
from .world import Gap
from .situations import LINKS,qualified,selection
from .reasoning import semantic_key
from .decoding_trace import traced

ANSWER='\0answer'
# A modal facet (how or where) is fully specified by its first few cuts. Each
# option can fork a world and run a complete clause decode, so the option list
# is bounded and its exhaustion is reported rather than hidden.
HOW_MODAL_OPTION_LIMIT=4
MONTHS={m:i for i,m in enumerate('january february march april may june july august september october november december'.split(),1)}

def date_term(words):
    low=[w.lower() for w in words]
    if len(low)==1 and low[0].isdigit() and len(low[0])==4 and int(low[0])>0:return Number(int(low[0]),'year')
    if len(low)==3:
        if low[0] in MONTHS:low=[low[1],low[0],low[2]]
        if low[0].isdigit() and low[1] in MONTHS and low[2].isdigit():
            try:return Ref(date(int(low[2]),MONTHS[low[1]],int(low[0])).isoformat(),'date')
            except ValueError:raise Gap('invalid_date')
    if len(low)==2 and low[0] in MONTHS and low[1].isdigit() and len(low[1])==4 and int(low[1])>0:return Ref(f'{int(low[1]):04d}-{MONTHS[low[0]]:02d}','date')
    return None

def temporal_term(words,seed):
    """Recurring periods are typed times, not invented calendar dates."""
    value=date_term(words)
    if value is not None:return value
    low=[w.lower() for w in words]
    if low[:1]==['the']:low=low[1:]
    spec=seed.get('recurring_times',{}).get(' '.join(low))
    return Ref(spec['name'],spec['sort']) if spec else None

def scope_root(n):
    if isinstance(n,Atom) and n.predicate=='qualified':return scope_root(dict(n.roles)['content'])
    if isinstance(n,Form) and n.op=='and':return any(scope_root(x) for x in n.args)
    return isinstance(n,Form) and n.op not in LINKS or isinstance(n,Atom) and n.predicate in {'goal','modal_unspecified','inquiry'}

def subject(n):
    if isinstance(n,Atom):
        r=dict(n.roles)
        if n.predicate=='qualified':return subject(r['content'])
        return r.get('subject')
    if isinstance(n,Form) and n.op in LINKS:return subject(n.args[0])
    if isinstance(n,Form) and n.op=='and':
        refs={subject(x) for x in n.args};return next(iter(refs)) if len(refs)==1 else None
    return None


def participant_kinds(world,node):
    """Local referents exclude a resulting category, not another participant."""
    if isinstance(node,Ref):return {node} if node.sort=='kind' else set()
    if isinstance(node,Form):
        children=node.args if node.op=='and' else node.args[:1] if node.op in LINKS else ()
        return set().union(*(participant_kinds(world,c) for c in children))
    if not isinstance(node,Atom):return set()
    roles=dict(node.roles)
    if node.predicate=='qualified':return participant_kinds(world,roles['content'])
    relation=world.seed.get('relations',{}).get(node.predicate,{})
    if relation.get('complement'):return participant_kinds(world,roles.get(relation['complement']))
    spec=world.seed['frames'].get(node.predicate,{})
    selected=[role for role,kind in spec.get('roles',{'subject':'entity'}).items()
              if kind!='meaning' and role not in spec.get('category_roles',())]
    return set().union(*(participant_kinds(world,roles.get(role)) for role in selected))

def instructional_participants(world,node):
    """Explicit generic state/action bearers, with possession intact."""
    if isinstance(node,Form):
        if node.op in {'not','request','and','or','capable','permitted','obligatory','necessary','before','if'}:
            return set().union(*(instructional_participants(world,n) for n in node.args))
        return set()
    if not isinstance(node,Atom):return set()
    roles=dict(node.roles)
    if node.predicate=='qualified' and roles.get('occurrence') is False:
        return instructional_participants(world,roles['content'])
    spec=world.seed['frames'].get(node.predicate,{})
    from .transitions import role_types
    keys=('subject',) if node.predicate=='state' else tuple(k for k,v in role_types(spec).items() if v!='meaning' and k not in spec.get('constant_roles',{}) and k not in spec.get('category_roles',())) if spec else ()
    return {v for k in keys if (v:=roles.get(k)) is not None and (isinstance(v,Ref) and v.sort=='kind' or isinstance(v,Atom) and v.predicate=='possessed')}



def directive_body(node):
    """The same native request scope is used inside and across input units."""
    if isinstance(node,Form) and node.op=='request':
        body=node.args[0]
        if isinstance(body,Atom) or isinstance(body,Form) and body.op=='before':return body
    if isinstance(node,Form) and node.op=='if':return Form('if',(node.args[0],directive_body(node.args[1])))
    raise Gap('procedure_step_not_directive')


def ordered_request(nodes):
    """Canonical right-associated precedence; do not infer order from AND."""
    def leaves(n):
        if isinstance(n,Form) and n.op=='before':
            yield from leaves(n.args[0]);yield from leaves(n.args[1])
        else:yield n
    steps=[step for node in nodes for step in leaves(directive_body(node))]
    if not 1<=len(steps)<=8:raise Gap('procedure_step_budget')
    result=steps[-1]
    for step in reversed(steps[:-1]):result=Form('before',(step,result))
    return Form('request',(result,))

def nominal_function(g,words,text,decode):
    """An explicitly classified noun owns its following purpose description.
    Missing purpose knowledge preserves the classification and scoped gap.
    """
    low=[w.lower() for w in words];seed=g.w.seed
    for i in range(1,len(words)-1):
        marker=low[i:i+2]
        gerund=low[i]=='for' and low[i+1] in seed.get('gerunds',{})
        reduced=marker in (['used','to'],['used','for'],['used','by']) and i>1 and low[i-1] not in {'is','are','was','were'}
        if not (gerund or reduced):continue
        before=g.w.fork()
        try:a,ao=decode(words[:i])
        except Gap:
            g.w.__dict__.update(before.__dict__);continue
        s=subject(a)
        if not isinstance(a,Atom) or a.predicate!='isa' or s is None:
            g.w.__dict__.update(before.__dict__);continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            if gerund:b=atom('function',subject=s,content=gg.function_content(s,words[i+1:],text))
            else:b=gg.pred(s,['is']+words[i:],text)
            from .grounding import resolve
            b=resolve(trial,b);trial.holes.clear();g.w.__dict__.update(trial.__dict__)
        except Gap as exc:
            from .reading import partial
            b=partial(s,words[i:],'embedded_complement:'+str(exc))[0]
            if gerund or marker in (['used','to'],['used','for']):b=atom('function',subject=s,content=b)
        from .reading import conjunction
        return conjunction((a,ao),(b,False))
    return None

PURPOSE_SCOPES={'capable','possible','permitted','obligatory','necessary','future','past','not','exists'}

def controlled_subject(node,*,outer=False):
    """Read the controller through one owned scope without asserting its body."""
    if outer:
        # Metadata outside this operand cannot free one of its bound members.
        from .reasoning import free_vars
        owner=controlled_subject(node)
        return owner if free_vars(owner)<=free_vars(node) else None
    if isinstance(node,Form) and node.op in PURPOSE_SCOPES|{'ongoing','perfect'}:return controlled_subject(node.args[0])
    if isinstance(node,Atom) and node.predicate in {'qualified','modal_unspecified'}:return controlled_subject(dict(node.roles)['content'])
    if isinstance(node,Atom) and node.predicate=='goal':return dict(node.roles).get('owner')
    return subject(node)

def property_condition_bearers(node):
    """Read local property participants without projecting any guard scope."""
    from .grounding import condition_bearer
    if isinstance(node,Atom) and node.predicate in {'qualified','modal_unspecified'}:
        return property_condition_bearers(dict(node.roles)['content'])
    if isinstance(node,Form) and node.op in (PURPOSE_SCOPES-{'exists'})|{'and','or','ongoing','perfect'}:
        parts=[property_condition_bearers(child) for child in node.args]
        return set().union(*parts) if all(part is not None for part in parts) else None
    if not isinstance(node,Atom) or node.predicate not in {'state','unresolved_property'}:return None
    bearer=condition_bearer(node)
    return {bearer} if bearer is not None else None

def scoped_condition_arguments(node):
    """Detect unavailable argument binders without projecting their bodies."""
    if isinstance(node,Form):
        return (isinstance(node.var,Var) and node.var.name.startswith('@argument:')
                or any(scoped_condition_arguments(child) for child in node.args))
    if isinstance(node,Atom):return any(scoped_condition_arguments(value) for _,value in node.roles)
    return False

def purpose_content(node,goal,occurrence=False):
    """Attach a purpose within the unique descriptive scope that owns it."""
    from .grounding import atoms
    targets=[a for a in atoms(node) if a.predicate in {'function','goal'}]
    if len(targets)>1:raise Gap('purpose_attachment_ambiguous')
    if not targets:
        if isinstance(node,Form) and node.op in PURPOSE_SCOPES:
            return Form(node.op,(purpose_content(node.args[0],goal),),node.var,node.domain)
        return Form('purpose',(qualified(node,occurrence),qualified(goal)))
    target=targets[0]
    def replace(value):
        if value is target:
            roles=dict(value.roles)
            roles['content']=Form('purpose',(qualified(roles['content']),qualified(goal)))
            return atom(value.predicate,**roles)
        if isinstance(value,Atom):return atom(value.predicate,**{k:replace(v) for k,v in value.roles})
        if isinstance(value,Form):return Form(value.op,tuple(replace(v) for v in value.args),value.var,replace(value.domain))
        return value
    return replace(node)

def gerund_description(g,words,text,depth):
    """A nominalized predicate retains its participant and native frame."""
    options=[]
    for i in range(1,len(words)):
        verb=g.w.seed.get('gerunds',{}).get(words[i].lower())
        if verb is None:continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            label=' '.join(w.lower() for w in words[:i])
            named=any(e.label==label and e.display for e in trial.entities.values())
            if not named and label not in trial.seed['kinds'] and all(w[:1].isupper() for w in words[:i]):raise Gap('nominal_process_actor_unresolved')
            actor=gg.np(words[:i],text,concept=True,as_kind=not named,allow_new=False)
            tail=[verb]+words[i+1:]
            node,occ=compose(gg,tail,text,depth=depth+1,anchor=actor) or gg.anchored(actor,tail,text)
            if occ:raise Gap('nominal_process_aspect_unresolved')
            options.append((node,trial))
        except Gap:pass
    if len({semantic_key(n) for n,_ in options})!=1:raise Gap('nominal_process_meaning_unresolved')
    node,trial=options[0];g.w.__dict__.update(trial.__dict__)
    return node,False

def event_nominal(g,words,text):
    """Seed-declared nominal roles build the same native event description."""
    low=[w.lower() for w in words]
    if low and low[0] in {'a','an','the'}:words=words[1:];low=low[1:]
    if not low:return None
    spec=g.w.seed.get('nominal_events',{}).get(low[0])
    if not spec:return None
    pattern=spec['pattern'];tail=words[1:];lows=low[1:]
    if not tail or not isinstance(pattern[0],list) or lows[0] not in pattern[0]:return None
    roles={};pos=0
    for index,part in enumerate(pattern):
        if isinstance(part,list):
            if pos>=len(tail) or lows[pos] not in part:raise Gap('nominal_event_separator')
            pos+=1;continue
        following=pattern[index+1] if index+1<len(pattern) else None
        end=len(tail)
        if isinstance(following,list):
            boundaries=[i for i in range(pos,len(tail)) if lows[i] in following]
            if len(boundaries)!=1:raise Gap('nominal_event_role_boundary')
            end=boundaries[0]
        roles[part]=g.np(tail[pos:end],text,concept=True,as_kind=True)
        pos=end
    if pos!=len(tail):raise Gap('nominal_event_unconsumed')
    node=atom(spec['frame'],**roles);g.w.check_frame(node)
    return node,Ref(spec['category'],'kind')

def topical_description(g,words,text,decode=None):
    """An explicit contextual selector is a ranked topic, not class identity."""
    low=[w.lower() for w in words]
    if not low or low[0]!='in' or ',' not in words:return None
    boundary=words.index(',');body=words[boundary+1:];lows=low[boundary+1:]
    # An additive supplement presupposes another relation but does not
    # restrict the matrix to a context. Keep the supplement's open scope;
    # never manufacture the elided relation or drop the matrix's own force.
    if (decode is not None and getattr(g.w,'active_reading',False) and not g.w.chronological
            and low[:3]==['in','addition','to'] and boundary>3 and body):
        from .grounding import constraints
        from .reading import open_attachment,conjunction
        before=g.w.fork()
        try:
            main,occ=decode(body)
            owner=controlled_subject(main)
            if occ or owner is None or not constraints(g.w,main):raise Gap('additive_matrix_unresolved')
            return conjunction((main,False),(open_attachment(owner,words[:boundary],'additive_context_open'),False))
        except Gap:
            g.w.__dict__.update(before.__dict__)
            return None
    for phrase,spec in g.w.seed.get('topic_selectors',{}).items():
        parts=phrase.split()
        for i in range(2,len(body)-len(parts)-2):
            if lows[i:i+len(parts)]!=parts or lows[i-1] not in {'is','are','am'}:continue
            group=lows[i-2]
            if group not in g.w.seed.get('discourse_groups',()):continue
            end=i+len(parts)
            if lows[end:end+1]==['the']:end+=1
            if end+2>=len(body) or lows[end] not in spec['prominence'] or lows[end+1] not in {'is','are'}:continue
            category=Ref(g.kind(body[:i-2]),'kind')
            context=g.np(words[1:boundary],text,as_kind=True)
            value=g.np(body[end+2:],text,concept=True,as_kind=True)
            node=atom(spec['relation'],subject=value,category=category,context=context,
                      observer=Ref(g.w.source+':'+group,'discourse'),prominence=Ref(lows[end],'order'))
            g.w.focus=value
            return node,False
    if decode is not None and getattr(g.w,'active_reading',False) and not g.w.chronological:
        # The delimiter gives the context its own source envelope. Retain
        # the matrix's native meaning and focus even when the kind of
        # context is unknown (domain, place, perspective, fiction, etc.).
        # Do not promote the matrix to a naked assertion.
        from .grounding import constraints
        from .reading import open_attachment
        from .language import ARTICLE,FUNCTION_WORDS,BE,HAVE,AUX,PRONOUN
        prefix=words[1:boundary]
        bare=prefix[1:] if prefix and prefix[0].lower() in ARTICLE else prefix
        if (not 1<=len(bare)<=4 or not body or not all(w.isalpha() or '-' in w for w in bare)
                or any(w.lower() in FUNCTION_WORDS|BE|HAVE|AUX|PRONOUN|set(g.w.forms)|set(g.w.seed['modal_forms']) for w in bare)):
            return None
        before=g.w.fork();trial=before.fork();gg=type(g)(trial)
        try:
            context=gg.np(prefix,text,as_kind=True,concept=True,allow_new=False,allow_label=True)
            if not isinstance(context,Ref) or context.sort!='kind':return None
            main,occ=decode(body)
            if occ:raise Gap('contextual_occurrence_unresolved')
            owner=controlled_subject(main,outer=True)
            # The explicit context delimiter owns the whole native body.
            # Independent conjuncts or an unresolved annotation need not
            # share a single controller for that scope to remain intact.
            if not constraints(g.w,main):raise Gap('contextual_matrix_unresolved')
            return open_attachment(owner,words[:boundary],'descriptive_context_open',context=context,content=main),False
        except Gap:
            # This is a speculative construction. Restore on failure.
            g.w.__dict__.update(before.__dict__)
            return None
    return None

def prerequisite_description(g,words,text):
    """Resource necessity is scoped to a native action, not an obligation
    imposed on the resource. Preserve ordinary agent-controlled modals.
    """
    low=[w.lower() for w in words];forms=g.w.seed.get('prerequisite_forms',{})
    if not low:return None
    # An explicitly fronted occurrence supplies the original process anchor.
    if low[0]=='for' and ',' in words and low[-1] in forms:
        boundary=words.index(',')
        if boundary<4 or low[-2] not in {'is','are'}:return None
        cuts=[i for i in range(2,boundary) if low[i]=='to']
        if len(cuts)!=1:raise Gap('prerequisite_event_boundary')
        i=cuts[0];process=g.np(words[1:i],text,as_kind=True)
        event,occ=g.anchored(process,words[i+1:boundary],text)
        if occ or not isinstance(event,Atom) or event.predicate!='happen':raise Gap('prerequisite_event_unresolved')
        resource=g.np(words[boundary+1:-2],text,concept=True,as_kind=True)
        g.w.focus=resource
        return atom(forms[low[-1]],subject=resource,object=event),False
    # Only a fully consumed, generic resource + infinitival action reading.
    # If the subject could control the action, do not silently choose the
    # resource reading instead of an obligation (or vice versa).
    cuts=[i for i in range(1,len(low)-3) if low[i] in {'is','are'}
          and low[i+1] in forms and low[i+2]=='to']
    fronted=low[0]=='to' and ',' in words and len(words)>5 and low[-2] in {'is','are'} and low[-1] in forms
    if fronted:
        boundary=words.index(',');resource_words=words[boundary+1:-2];action_words=words[1:boundary];relation=forms[low[-1]]
    elif len(cuts)==1:
        i=cuts[0];resource_words=words[:i];action_words=words[i+3:];relation=forms[low[i+1]]
    else:return None
    if not resource_words or not action_words or resource_words[0].lower() not in {'a','an'}:return None
    frame=g.w.seed['frames'].get(g.w.forms.get(action_words[0].lower()),{})
    expected=frame.get('roles',{}).get(frame.get('surface_subject','subject'))
    if not expected:return None
    trial=g.w.fork();gg=type(g)(trial)
    resource=gg.np(resource_words,text,as_kind=True,concept=True,allow_new=False)
    actor=Ref('person','kind')  # same generic instructional recipient as ordinary documentation
    if not fronted and trial.compatibility(resource,expected) is not False:return None
    if trial.compatibility(actor,expected) is not True:return None
    prior=set(trial.entities);trial.descriptive_scope=True
    body=gg.pred(actor,action_words,text,scoped=True)
    from .grounding import constraints, resolve
    from .reasoning import free_vars
    body=resolve(trial,body)
    trial.__dict__.pop('descriptive_scope',None)
    leaf=body
    while isinstance(leaf,Form) and leaf.op=='exists':leaf=leaf.args[0]
    if set(trial.entities)!=prior or free_vars(body) or not isinstance(leaf,Atom) or leaf.predicate not in trial.seed['frames'] or not constraints(trial,body):raise Gap('prerequisite_action_unresolved')
    trial.focus=resource;g.w.__dict__.update(trial.__dict__)
    return atom(relation,subject=resource,object=body),False


def qualitative_existence(g,words,text,query=False):
    """Qualitative cardinality names a domain without manufacturing members."""
    low=[w.lower() for w in words]
    if g.w.chronological or len(words)<4:return None
    prefix=(low[:2] in (['are','there'],['is','there'])) if query else (low[:2] in (['there','are'],['there','is']))
    if not prefix or low[2] not in g.w.seed.get('qualitative_quantifiers',()):return None
    domain=g.np(words[3:],text,query=query,concept=True,as_kind=True,allow_new=False)
    return atom('qualitative_count',subject=domain,quantity=Ref(low[2],'quantity')),False

def described_location(g,words,text):
    """Select a native location inside an evidenced nominal description.
    The answer retains its source context rather than asserting the predicate.
    """
    low=[w.lower() for w in words]
    if g.w.chronological or low[:2] not in (['where','do'],['where','does']):return None
    matches=[]
    for i in range(3,len(words)):
        frame=g.w.forms.get(low[i]);spec=g.w.seed['frames'].get(frame,{})
        pattern=spec.get('pattern',())
        if not pattern or not isinstance(pattern[-1],str) or spec['roles'].get(pattern[-1])!='place':continue
        suffix=[pattern[-2][0],ANSWER] if len(pattern)>1 and isinstance(pattern[-2],list) else [ANSWER]
        trial=g.w.fork();gg=type(g)(trial)
        try:
            label=' '.join(low[2:i]);generic=not trial.candidates(label)
            owner=gg.np(words[2:i],text,query=True,concept=True,as_kind=generic,allow_new=False)
            node,occ=gg.anchored(owner,words[i:]+suffix,text,True)
            if occ:continue
            query=atom('described_part',content=node,context=Var('@context','meaning'))
            if trial.ask(query)['status']=='supported':matches.append((query,trial))
        except Gap:pass
    if not matches:return None
    if len({semantic_key(n) for n,_ in matches})!=1:raise Gap('described_location_ambiguous')
    node,trial=matches[0];g.w.interpretation_refs.extend(trial.interpretation_refs)
    g.w.interpretation_refs.append('query_context:described_part')
    return node,False

@traced('scope_child','tokens')
def scoped_child(g,decode,tokens,owner,role,*,no_witness=False):
    from .grounding import construct_operand
    return construct_operand(g.w,tokens,decode,owner,role,no_witness=no_witness)


def independent_child(words,*,allow_definite=False):
    """A missing sibling cannot license resolving an anaphor against stale
    context. Require an explicit operand and no dependent reference before
    recovering a different clause after an unresolved antecedent.
    """
    from .language import PRONOUN
    dependent=PRONOUN|{'my','your','his','her','its','our','their','this','that','these','those','former','latter','there','such','same'}
    if not allow_definite:dependent.add('the')
    return bool(words) and not any(w.lower() in dependent for w in words)


def definite_guard_binders(g,words,text,depth):
    """A definite guard participant is a bound description, not a witness.

    Only the clause-initial definite nominal before the guard's first finite
    predicate is proposed. Its domain is decoded as a concept without creating
    an entity; a failed or non-kind domain leaves the ordinary open operand
    instead of inventing a type. The caller owns the returned binder.
    """
    low=[w.lower() for w in words]
    start=1 if low and low[0] in g.w.seed.get('epistemic_adverbs',{}) else 0
    if low[start:start+1]!=['the']:return []
    finite=(set(g.w.forms)|set(g.w.seed.get('modal_forms',{}))
            |{'is','are','was','were','has','have','had','not'})
    cut=next((i for i in range(start+1,len(low)) if low[i] in finite),len(low))
    span=words[start:cut]
    if len(span)<2:return []
    trial=g.w.fork();gg=type(g)(trial)
    try:domain=gg.np(span[1:],text,as_kind=True,concept=True,
                     allow_new=False,allow_label=True)
    except Gap:return []
    if not isinstance(domain,Ref) or domain.sort!='kind':return []
    from .grounding import digest
    variable=Var('@conditional:'+digest(
        [g.w.input_id,depth,[str(w) for w in span]])[:16],'entity')
    return [(variable,domain)]


def embedded_interrogative(g,words,cut,text,depth):
    """Keep an ``if`` complement inside a person-subject modal predicate.

    ``know if``, ``check if`` and an open ``wonder if`` describe an
    interrogative object. They are not a matrix plus an independent condition,
    so the conditional constructor must not hoist them into ``if(X, Y)``. The
    question operand remains owned by an open matrix wrapper; no answer,
    witness or fact is produced.
    """
    prefix=words[:cut-1] if words[cut-1]==',' else words[:cut]
    if len(prefix)<2:return None
    trial=g.w.fork();gg=type(g)(trial)
    try:matrix,mo=gg.clause(prefix,text,False)
    except Gap:return None
    if mo or not isinstance(matrix,Atom):return None
    owner=controlled_subject(matrix)
    if (not isinstance(owner,Ref) or trial.compatibility(owner,'person') is not True):
        return None
    fields=dict(matrix.roles)
    if matrix.predicate=='unresolved_action':
        surface=str(fields.get('surface',''))
    elif (matrix.predicate=='unresolved_fragment'
          and str(fields.get('reason','')).startswith('predicate_open:missing_operand')):
        surface=str(fields.get('surface',''))
    else:return None
    # The verb must be the last thing before IF: an explicit object already
    # owns the complement and the ordinary conditional reading applies.
    if surface.split()[-1:]!=[prefix[-1].lower()]:return None
    def decode_question(tokens,owner):
        return (compose(gg,tokens,text,depth=depth+1,anchor=owner)
                or gg.clause(tokens,text,False))
    tail=words[cut+1:]
    condition,_=scoped_child(gg,decode_question,tail,None,'interrogative',no_witness=True)
    g.w.__dict__.update(trial.__dict__)
    from .reading import open_attachment
    return open_attachment(owner,words,'embedded_interrogative_scope',
                           content=Form('question',(condition,)),operand=matrix),False


def directive_consequence(g,words,text):
    """Read an imperative consequent through the existing request scope.

    The enclosing conditional keeps the guard; the directive's own operand
    names only the requested action and its explicit participants. Bound guard
    participants are not exported into that operand, and no effect, witness or
    occurrence follows from a request.
    """
    trial=g.w.fork()
    fields=('conditional_participants','_conditional_reference_scope',
            'instructional_scope')
    prior={key:(key in trial.__dict__,trial.__dict__.get(key)) for key in fields}
    trial.__dict__.pop('conditional_participants',None)
    trial.__dict__.pop('_conditional_reference_scope',None)
    trial.instructional_scope=True
    try:node=type(g)(trial).instruction(words,text)
    except Gap:node=None
    finally:
        for key,(present,value) in prior.items():
            if present:trial.__dict__[key]=value
            else:trial.__dict__.pop(key,None)
    if node is None:return None
    g.w.__dict__.update(trial.__dict__)
    return node,False


def standalone_quotation(words):
    """One balanced whole-source quote owns its existing token span."""
    from .decoding_trace import quotation_regions,quotation_mark,QUOTATION_PAIRS
    bounded=words
    while bounded and bounded[-1] in {'.','?','!'}:bounded=bounded[:-1]
    if len(bounded)<3 or quotation_mark(bounded[0]) not in QUOTATION_PAIRS:return None
    if quotation_regions(bounded)!=((0,len(bounded)-1),):return None
    content=bounded[1:-1]
    while content and content[-1] in {'.','?','!'}:content=content[:-1]
    return content or None


def postposed_attribution(words,seed):
    """An explicit speaker owns one or two exact quoted content regions."""
    from .decoding_trace import quotation_regions,quotation_mark,QUOTATION_PAIRS
    bounded=words
    while bounded and bounded[-1] in {'.','?','!'}:bounded=bounded[:-1]
    if not bounded or quotation_mark(bounded[0]) not in QUOTATION_PAIRS:return None
    regions=quotation_regions(bounded)
    if not regions or len(regions)>2 or regions[0][0]!=0:return None
    end=regions[0][1]
    if len(regions)==2:
        if regions[1][1]!=len(bounded)-1:return None
        speaker=bounded[end+1:regions[1][0]]
    else:speaker=bounded[end+1:]
    while speaker and speaker[0]==',':speaker=speaker[1:]
    while speaker and speaker[-1]==',':speaker=speaker[:-1]
    if len(speaker)<2:return None
    forms={f:spec for spec in seed.get('clause_frames',{}).values() for f in spec['forms']}
    from .lexical_reconciliation import rank_labels,MIN_MARGIN
    def speech_form(surface):
        rows=rank_labels(surface,forms,verbs=True)
        leading=[row for row in rows if rows[0]['score']-row['score']<=MIN_MARGIN] if rows else []
        if not leading or len({(forms[row['target']]['frame'],forms[row['target']]['role']) for row in leading})!=1:return None,None,None
        selected=leading[0]
        return selected['target'],forms[selected['target']],selected
    form,spec,lexical=speech_form(speaker[-1].lower())
    initial=False
    if spec is None:
        form,spec,lexical=speech_form(speaker[0].lower());initial=spec is not None
    if spec is None:return None
    perfect=not initial and form in seed['completed_forms'] and len(speaker)>2 and speaker[-2].lower() in {'have','has','had'}
    actor=speaker[1:] if initial else speaker[:-2] if perfect else speaker[:-1]
    attribution_time=None
    if initial and len(actor)>2 and actor[-2].lower()=='one':
        period=temporal_term(actor[-1:],seed)
        if period is not None:
            attribution_time=Ref('unspecified_'+period.name,'relative_time');actor=actor[:-2]
    groups=[]
    for start,end in regions:
        content=bounded[start+1:end]
        while content and content[-1] in {',','.','?','!'}:content=content[:-1]
        if not content:return None
        groups.append(content)
    return {'actor':actor,'form':form,'spec':spec,'perfect':speaker[-2].lower() if perfect else None,
            'tail':[t for content in groups for t in content],'quoted':True,'groups':groups,
            'attribution_time':attribution_time,'attribution_lexical':lexical}


def quotation_receipt(world,body,groups):
    """Record discontiguous content ownership in the existing source trace."""
    from .decoding_trace import SourceToken
    from .grounding import digest
    if not all(group and all(isinstance(t,SourceToken) for t in group) for group in groups):return
    world.interpretation_refs.append('quotation_content:'+json.dumps({
        'source':world.input_id,'body':digest(body),
        'spans':[[group[0].start,group[-1].end] for group in groups]},sort_keys=True,separators=(',',':')))


def quoted_sequence(g,words,text,decode):
    """Decode sentences inside the caller's one scoped World transaction."""
    from .reading import owned_source_units,conjunction,open_attachment
    from .grounding import construct_operand
    units=owned_source_units(words)
    if len(units)==1:return decode(words,None)
    parts=[]
    for tokens in units:
        try:node,occ=construct_operand(g.w,tokens,decode,None,'quoted_sentence')
        except Gap as exc:
            # Local ambiguity/exhaustion retains an owned pending operand;
            # it cannot erase independently decoded quoted siblings.
            node=open_attachment(None,tokens,'quoted_sentence:'+str(exc),
                                 resolution_status=exc.detail.get('resolution_status','open'))
            occ=False
        if occ:node=Form('past',(node,))
        parts.append((node,False));g.w.remember_discourse(node)
    return conjunction(*parts)


def owned_quotation(words,seed):
    """A standalone quote, attribution or naming owns its quoted operand."""
    from .decoding_trace import unowned_quotation
    from .reading import owned_designation_quotation
    if standalone_quotation(words) is not None:return True
    if owned_designation_quotation(words,seed):return True
    if postposed_attribution(words,seed) is not None:return True
    forms={f for spec in seed.get('clause_frames',{}).values() for f in spec['forms']}
    for i in range(1,len(words)-2):
        if words[i].lower() not in forms or unowned_quotation(words[:i]):continue
        tail=words[i+1:]
        if tail and tail[0].lower()=='that':tail=tail[1:]
        if standalone_quotation(tail) is not None:return True
    return False


def instrumental_method(g,matrix,method,text,depth,anchor=None,*,fronted=False):
    """Attach a controlled method inside its matrix's native force."""
    from .language import unresolved
    from .grounding import resolve
    trial=g.w.fork();gg=type(g)(trial)
    main,occ=compose(gg,matrix,text,depth=depth+1,anchor=anchor) or (
        gg.anchored(anchor,matrix,text) if anchor is not None else gg.clause(matrix,text))
    if occ or set(trial.entities)!=set(g.w.entities):
        raise Gap('instrumental_matrix_scope_unresolved')
    def attach(node):
        # Rebuild the exact force envelope. Existential participants stay in
        # the full matrix operand; moving its binder would change ownership.
        if fronted and isinstance(node,Form) and node.op in {'not','capable','possible','permitted','obligatory','necessary'} and len(node.args)==1:
            return Form(node.op,(attach(node.args[0]),),node.var,node.domain)
        if fronted and isinstance(node,Atom) and node.predicate=='modal_unspecified':
            roles=dict(node.roles);roles['content']=attach(roles['content'])
            return atom(node.predicate,**roles)
        body=node
        while isinstance(body,Form) and body.op=='exists':body=body.args[0]
        spec=trial.seed['frames'].get(body.predicate,{}) if isinstance(body,Atom) else {}
        owner=dict(body.roles).get(spec.get('surface_subject','subject')) if spec else None
        if not spec and getattr(trial,'active_reading',False):
            from .concepts import guarded_action_view
            opened=guarded_action_view(body)
            # An unknown predicate can still own an explicit controller.
            # Its full original guard remains in the method's matrix. A
            # passive patient is never substituted for the missing actor.
            if opened is not None:owner=opened['action'][1].get('subject')
        if (not isinstance(owner,Ref) or owner.sort!='kind'
                or unresolved(node) and not getattr(trial,'active_reading',False)):
            raise Gap('instrumental_matrix_scope_unresolved')
        result=resolve(trial,gg.pred(owner,method,text,scoped=True));trial.holes.clear()
        if unresolved(result) or set(trial.entities)!=set(g.w.entities):
            raise Gap('instrumental_method_unresolved')
        return Form('means',(qualified(node),qualified(result)))
    return attach(main),trial


@traced('composition','words')
def controlled_predicate_start(g,surface):
    """An infinitival boundary can own an unfamiliar lexical predicate.

    Syntax supplies the role, not its implementation. The matrix constructor
    still has to close independently and an unknown goal remains typed open.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    surface=surface.lower()
    return (surface in g.w.forms or surface.isalpha() and surface not in
            ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(g.w.seed['modal_forms'])
            |set(g.w.seed['kinds'])|set(g.w.seed['properties']))


def compose(g,words,text,query=False,depth=0,anchor=None):
    """Return None if no new operator is involved; otherwise a native meaning.
    Explicit modifiers take precedence over an opaque unknown action.
    """
    if depth>12:raise Gap('composition_depth')
    low=[w.lower() for w in words]
    seed=g.w.seed
    if not words:raise Gap('empty_composition')
    def decode(tokens,owner):
        x=compose(g,tokens,text,query,depth+1,owner)
        if x is None:
            if owner is None and not query and getattr(g.w,'instructional_scope',False):
                directive=g.instruction(tokens,text)
                if directive is not None:return directive,False
            return g.anchored(owner,tokens,text,query) if owner is not None else g.clause(tokens,text,query)
        return x
    def child(tokens):return decode(tokens,anchor)
    if (not query and anchor is None and not g.w.chronological
            and getattr(g.w,'active_reading',False)):
        quoted=standalone_quotation(words)
        if quoted is not None:
            from .grounding import construct_scoped_operand
            # Reuse the existing scoped transaction: source participants,
            # changes, focus and lexical guesses cannot escape this operand.
            parser=lambda tokens,_: quoted_sequence(g,tokens,text,decode)
            body,_=construct_scoped_operand(g.w,quoted,parser,None,'quoted_content')
            quotation_receipt(g.w,body,[quoted])
            return atom('quotation',content=body),False
    # An explicit propositional denial owns its complete THAT complement. The
    # embedded clause keeps its own binders and occurrence; only its truth is
    # denied. This is the ordinary native negation operator, not a fact.
    if not query and anchor is None and not g.w.chronological and getattr(g.w,'active_reading',False):
        for prefix in (['it','is','not','true','that'],
                       ['it','is','not','the','case','that'],
                       ['it','is','false','that']):
            if low[:len(prefix)]==prefix and len(words)>len(prefix):
                body,occurrence=scoped_child(g,decode,words[len(prefix):],None,'negated_content')
                return Form('not',(Form('past',(body,)) if occurrence else body,)),False
    # Fronted methods use the same native controller and binder checks as
    # postposed methods. Their original token spans are never reordered.
    if not query and anchor is None and not g.w.chronological and low[0]=='using' and ',' in low:
        boundary=low.index(',')
        if 1<boundary<len(words)-1:
            method=[seed['gerunds']['using']]+words[1:boundary]
            candidate,trial=instrumental_method(g,words[boundary+1:],method,text,depth,fronted=True)
            g.w.__dict__.update(trial.__dict__)
            return candidate,False
    # A fronted nominal temporal context is not the matrix subject. Keep
    # its exact open event/time operand and the scoped matrix together.
    # Do not infer that the named process happened, or a causal relation.
    if not query and anchor is None and not g.w.chronological and getattr(g.w,'active_reading',False):
        if low[0]=='even' and low[1:2] in (['though'],['although']):
            return decode(words[1:],None)
        if low[0] in {'during','since'} and ',' in low:
            end=low.index(',');prefix=words[1:end]
            finite={'is','are','was','were','has','have','had'}|set(g.w.forms)|set(seed['modal_forms'])
            if prefix and end+1<len(words) and not set(low[1:end])&finite and '(' not in low[:end]:
                from .reading import owned_event_operand,open_attachment
                from .grounding import construct_scoped_operand,blocking_gap
                try:context=owned_event_operand(g,prefix,text)
                except Gap as exc:
                    context=open_attachment(None,prefix,'event_temporal_operand_open:'+str(exc),resolution_status=exc.detail.get('resolution_status','open'))
                matrix,occ=construct_scoped_operand(g.w,words[end+1:],decode,None,'event_temporal_matrix')
                return open_attachment(None,words,'event_temporal_context_open',marker=low[0],operand=context,content=qualified(matrix,occ)),False
    # Explicit temporal ordering inside an instructional request. A plain AND
    # is not ordering. A leading condition owns the whole subsequent request.
    if not query and anchor is None and getattr(g.w,'instructional_scope',False) and 'then' in low and low[0] not in {'if','unless','before','after','when','while'}:
        cuts=[i for i,w in enumerate(low) if w=='then']
        if len(cuts)>7:raise Gap('procedure_step_budget')
        # Only explicit top-level sequence markers; no guessed scope for
        # trailing IF or a then inside an embedded nominal.
        if '(' in low or ')' in low:raise Gap('procedure_attachment_unresolved')
        parts=[];start=0
        for end in cuts+[len(words)]:
            part=words[start:end]
            while part and part[-1].lower() in {',','and',';'}:part=part[:-1]
            if not part or ('if' in [w.lower() for w in part] and part[0].lower()!='if'):raise Gap('procedure_condition_scope_unresolved')
            parts.append(part);start=end+1
        previous=g.w.__dict__.get('conditional_participants');local=set(previous or ())
        steps=[]
        try:
            for part in parts:
                g.w.conditional_participants=tuple(sorted(local,key=repr))
                node,occ=child(part)
                if occ:raise Gap('procedure_occurrence_unresolved')
                directive_body(node)
                steps.append(node);local.update(instructional_participants(g.w,node))
        finally:
            if previous is None:g.w.__dict__.pop('conditional_participants',None)
            else:g.w.conditional_participants=previous
        return ordered_request(steps),False
    # An explicit fronted comparison qualifies a separately decoded matrix.
    # It is neither an identity assertion nor a causal link.
    aside=None
    if not query and anchor is None and getattr(g.w,'active_reading',False) and ',' in low:
        # Delimited nonrestrictive comparison can intervene between the
        # subject and its predicate. Preserve its own operand, not its words
        # as part of the subject's identity. Parenthetical attachments are
        # still handled by the existing structure reader.
        a=low.index(',')
        b=next((j for j in range(a+2,len(words)) if low[j]==','),None)
        finite=set(g.w.forms)|set(seed['modal_forms'])|{'is','are','was','were','has','have','had'}
        if (a>0 and b is not None and b+1<len(words) and low[a+1]=='like'
                and low[b+1] in finite and not any(w in finite for w in low[:a])
                and '(' not in low[a+2:b] and ')' not in low[a+2:b]):
            aside=(words[:a]+words[b+1:],words[a+2:b])
    if not query and anchor is None and (aside is not None or low[0]=='like' and ',' in low):
        if aside is None:
            boundary=low.index(',')
            if boundary<2 or boundary==len(words)-1:raise Gap('analogy_operand_missing')
            matrix,phrase=words[boundary+1:],words[1:boundary]
        else:matrix,phrase=aside
        main,occ=child(matrix);owner=controlled_subject(main)
        # A purpose/causal tree has a controller in its matrix.
        if owner is None and isinstance(main,Form) and main.op in {'purpose','means','because'}:owner=controlled_subject(main.args[0])
        if owner is None:raise Gap('analogy_subject_unresolved')
        before=g.w.fork()
        try:
            if not g.w.chronological and phrase[0].lower()=='your':
                item=g.np(phrase[1:],text,as_kind=True,concept=True,allow_new=False)
                comparison=atom('perspective_reference',subject=item,perspective=Ref(g.w.source+':reader','discourse'))
            else:comparison=g.np(phrase,text,as_kind=not g.w.chronological,concept=True,allow_new=False)
            analogy=atom('analogy',subject=owner,comparison=comparison)
            from .relational import report
            state,_,_=report(g.w,analogy)
            if state is not True:raise Gap('analogy_comparison_ungrounded')
        except Gap as exc:
            g.w.__dict__.update(before.__dict__)
            from .reading import partial
            analogy=partial(owner,phrase,'analogy_comparison:'+str(exc))[0]
        g.w.focus=owner
        from .reading import conjunction
        return conjunction((main,occ),(analogy,False))
    # A meaning-valued frame owns its entire complement, including nested
    # conditionals and causal clauses. Attribution never promotes its content.
    if not query and anchor is None:
        postposed=postposed_attribution(words,seed)
        plans=[postposed] if postposed is not None else []
        clause_forms={f:spec for spec in seed.get('clause_frames',{}).values() for f in spec['forms']}
        for i in range(1,len(words)-1):
            spec=clause_forms.get(low[i])
            if not spec:continue
            if any(w in {'if','unless','before','after','because','while','when','but','although','though','which','who'} for w in low[:i]):continue
            perfect=low[i] in seed['completed_forms'] and low[i-1] in {'have','has','had'} and i>1
            end=i-1 if perfect else i
            if any(w in set(g.w.forms)|set(seed['modal_forms'])|{'is','are','was','were','has','have','had'} for w in low[1:end]):continue
            tail=words[i+1:];tail=tail[1:] if tail and tail[0].lower()=='that' else tail
            content=standalone_quotation(tail)
            plans.append({'actor':words[:end],'spec':spec,'form':low[i],
                          'perfect':low[i-1] if perfect else None,
                          'tail':content if content is not None else tail,
                          'quoted':content is not None,'groups':[content] if content is not None else []})
        for plan in plans:
            trial=g.w.fork();gg=type(g)(trial)
            started=False
            try:
                if plan.get('attribution_lexical'):
                    from .lexical_reconciliation import record_selection
                    record_selection(trial,{**plan['attribution_lexical'],'category':'action'})
                actor=gg.np(plan['actor'],text,expected='person',subject=True)
                started=True
                tail=plan['tail'];quoted=plan['quoted'];spec=plan['spec']
                outer_speaker,outer_addressee=trial.speaker,trial.addressee
                if quoted:trial.speaker=actor;trial.addressee=None
                parser=lambda tokens,_: compose(gg,tokens,text,depth=depth+1) or gg.clause(tokens,text)
                if quoted:
                    single=parser
                    if len(plan['groups'])>1:
                        from .narrative import quoted_groups
                        parser=lambda tokens,_: quoted_groups(gg,plan['groups'],text,single)
                    else:parser=lambda tokens,_: quoted_sequence(gg,tokens,text,single)
                # Attributed or quoted content has its own participants. A
                # generic antecedent from the enclosing clause must not own a
                # pronoun inside this content.
                prior_antecedents=getattr(trial,'generic_antecedents',None)
                had_antecedents='generic_antecedents' in trial.__dict__
                trial.__dict__.pop('generic_antecedents',None)
                try:
                    if getattr(trial,'active_reading',False):
                        from .grounding import construct_scoped_operand
                        body,completed=construct_scoped_operand(trial,tail,parser,actor,'attributed_content')
                    else:body,completed=scoped_child(gg,parser,tail,actor,'attributed_content',no_witness=True)
                finally:
                    if had_antecedents:trial.generic_antecedents=prior_antecedents
                    else:trial.__dict__.pop('generic_antecedents',None)
                if completed:body=Form('past',(body,))
                trial.speaker,trial.addressee=outer_speaker,outer_addressee
                if quoted:quotation_receipt(trial,body,plan['groups'])
                node=atom(spec['frame'],subject=actor,**{spec['role']:body})
                trial.check_frame(node);trial.focus=actor;g.w.__dict__.update(trial.__dict__)
                if plan.get('attribution_time') is not None:
                    if plan['form'] in seed['completed_forms']:node=Form('past',(node,))
                    return qualified(node,False,time=plan['attribution_time']),False
                if plan['perfect']:return Form('past' if plan['perfect']=='had' else 'perfect',(node,)),False
                if getattr(trial,'active_reading',False) and plan['form'] in seed['completed_forms']:
                    return Form('past',(node,)),False
                return node,plan['form'] in seed['completed_forms']
            except Gap as exc:
                if started:raise exc
    if not query and anchor is None and not g.w.chronological:
        examples=g.example_classification(words,text)
        if examples is not None:return examples
        quantity=qualitative_existence(g,words,text)
        if quantity is not None:return quantity
        topical=topical_description(g,words,text,child)
        if topical is not None:return topical
        prerequisite=prerequisite_description(g,words,text)
        if prerequisite is not None:return prerequisite
        # Definition bodies are scoped, not actual occurrences. Different
        # definitional surfaces feed one body decoder and one projection.
        for j in range(1,len(words)-2):
            if low[j]!='is':continue
            category=None;start=None;nominal_body=False;relative_body=False
            nominal=event_nominal(g,words[j+1:],text)
            if nominal is not None:
                body,category=nominal
                owner=g.np(words[:j],text,as_kind=True);g.w.focus=owner
                return atom('definition',subject=owner,kind=category,content=body),False
            if low[j+1] in {'how','when'}:
                # The form defines a meaning, but does not by itself prove
                # a process category (e.g. an instrument can be 'how' too).
                category=Ref('entity','kind');start=j+2
            elif low[j+1] in {'a','an','the'}:
                candidates=[]
                for i in range(j+3,len(words)-2):
                    size=2 if low[i:i+2]==['in','which'] else 1 if low[i] in {'when','of','that','which'} else 0
                    if not size:continue
                    try:kind=Ref(g.kind(words[j+1:i]),'kind')
                    except Gap:continue
                    if 'process' in g.w.ancestors(kind.name):candidates.append((kind,i+size,low[i]=='of',size==1 and low[i] in {'that','which'}))
                if len(candidates)!=1:continue
                category,start,nominal_body,relative_body=candidates[0]
            if start is None:continue
            owner=g.np(words[:j],text,as_kind=True);trial=g.w.fork();gg=type(g)(trial)
            prior_scope=trial.__dict__.get('descriptive_scope');had_scope='descriptive_scope' in trial.__dict__
            trial.descriptive_scope=True
            def read_body(tokens):
                lows=[w.lower() for w in tokens]
                # An explicit connective supplies scope even when the
                # complement is not understood. Keep the known main part.
                indices=[i for i in range(1,len(tokens)-1) if lows[i] in {'when','without'}]
                if indices:
                    i=indices[0];left,lo=read_body(tokens[:i]);before=trial.fork()
                    try:
                        if lows[i]=='when':right,ro=read_body(tokens[i+1:])
                        else:
                            who=subject(left);tail=tokens[i+1:];first=bool(tail and tail[-1].lower()=='first')
                            if first:tail=tail[:-1]
                            verb=seed.get('gerunds',{}).get(tail[0].lower()) if tail else None
                            if who is None or verb is None:raise Gap('negative_activity_unresolved')
                            right,ro=gg.anchored(who,[verb]+tail[1:],text)
                            # The exclusion is inside this process description,
                            # with explicit order when the source says 'first'.
                            right=Form('before' if first else 'during',(right,left))
                        if ro or set(trial.entities)!=set(before.entities):raise Gap('definition_condition_scope_unresolved')
                    except Gap as exc:
                        from .reading import partial
                        trial.__dict__.update(before.__dict__);right,ro=partial(subject(left),tokens[i+1:],'definition_condition:'+str(exc))
                    if lows[i]=='when':return Form('while',(left,right)),lo or ro
                    return Form('and',(left,Form('not',(right,)))),lo or ro
                return compose(gg,tokens,text,depth=depth+1) or gg.clause(tokens,text)
            try:
                if relative_body:
                    body,occ=compose(gg,words[start:],text,depth=depth+1,anchor=owner) or gg.anchored(owner,words[start:],text)
                else:body,occ=gerund_description(gg,words[start:],text,depth) if nominal_body else read_body(words[start:])
                if occ or set(trial.entities)!=set(g.w.entities):raise Gap('process_body_scope_unresolved')
            except Gap as exc:
                from .reading import partial
                trial=g.w.fork();body=partial(owner,words[start:],'definition_body:'+str(exc))[0]
            if had_scope:trial.descriptive_scope=prior_scope
            else:trial.__dict__.pop('descriptive_scope',None)
            g.w.__dict__.update(trial.__dict__);g.w.focus=owner
            return atom('definition',subject=owner,kind=category,content=body),False
    # A spatial example qualifies the described situation; it does not
    # introduce a real scene object or assert the exemplar's location.
    if not query and not g.w.chronological:
        bounds=[i for i in range(1,len(words)-4) if low[i:i+3]==[',','such','as'] and low[i+3] in {'in','on','at'}]
        if bounds:
            if len(bounds)!=1:raise Gap('circumstance_example_boundary')
            i=bounds[0];main,occ=child(words[:i]);matrix=main
            if isinstance(matrix,Form) and matrix.op=='generic':matrix=matrix.args[0]
            if isinstance(matrix,Form) and matrix.op in {'while','during','if'}:matrix=matrix.args[0]
            owner=subject(matrix)
            if owner is None or occ:raise Gap('circumstance_example_scope')
            place=g.np(words[i+4:],text,concept=True,as_kind=True,allow_new=False)
            example=atom('located',subject=owner,location=place,relation=Ref(low[i+3],'spatial'))
            return atom('exemplified',content=main,examples=atom('illustration',subject=example)),False
    # A supplementary participle can name a method of the matrix action.
    # The native lexical frame licenses that link; arbitrary gerunds do not.
    if not query:
        for i in range(1,len(words)-2):
            if words[i]!=',':continue
            verb=seed.get('gerunds',{}).get(low[i+1])
            frame=g.w.forms.get(verb)
            link=seed.get('participial_connectors',{}).get(frame)
            if not link:continue
            # The instrumental constructor owns this explicit comma. Try
            # it before generic open supplements can obscure a controller
            # that the matrix already supplies, even with an unknown verb.
            if low[i+1]=='using' and not g.w.chronological:
                try:candidate,trial=instrumental_method(g,words[:i],[verb]+words[i+2:],text,depth,anchor)
                except Gap:continue
                g.w.__dict__.update(trial.__dict__)
                return candidate,False
            main,occ=child(words[:i]);owner=subject(main)
            if owner is None or scope_root(main):raise Gap('supplementary_method_scope_unresolved')
            prior=g.w.__dict__.get('semantic_antecedents');had='semantic_antecedents' in g.w.__dict__
            g.w.semantic_antecedents=main
            try:method,completed=decode([verb]+words[i+2:],owner)
            finally:
                if had:g.w.semantic_antecedents=prior
                else:g.w.__dict__.pop('semantic_antecedents',None)
            if completed:raise Gap('supplementary_method_aspect_unresolved')
            if isinstance(owner,Ref):g.w.focus=owner
            return Form(link,(qualified(main,occ),qualified(method,occ))),False
    # In an explicitly functional/intended description, 'so [that]' gives
    # the purpose of the described action. Otherwise it reports a result:
    # B because A, preserving each operand's own scope and grammatical aspect.
    level=0;purposes=[]
    for i,w in enumerate(low):
        if w=='(':level+=1
        elif w==')':level-=1
        elif level==0 and w=='so':purposes.append(i)
    if not query and purposes:
        i=purposes[0]
        if i==0 or i==len(words)-1:raise Gap('purpose_operand_missing')
        # A preceding relative/supplement owns its following purpose. Decode
        # that attachment first, just as for the other clause connectives.
        if any(w in {'which','who','whom','that','('} for w in low[:i]):
            from .reading import structures
            structured=structures(g,words,text,depth,anchor,decode)
            if structured is not None:return structured
        left=words[:i-1] if words[i-1]==',' else words[:i]
        main,occ=child(left)
        from .grounding import atoms
        functional=any(a.predicate in {'function','goal'} for a in atoms(main)) or getattr(g.w,'functional_scope',False)
        tail=words[i+2:] if low[i+1]=='that' else words[i+1:]
        if not tail:raise Gap('purpose_operand_missing')
        before=g.w.fork()
        previous={key:g.w.__dict__.get(key) for key in ('semantic_antecedents','functional_scope')}
        present={key:key in g.w.__dict__ for key in previous}
        g.w.semantic_antecedents=main
        if functional:g.w.functional_scope=True
        try:
            goal,completed=decode(tail,None)
            if functional and set(g.w.entities)!=set(before.entities):raise Gap('purpose_witness_unresolved')
            if functional and completed:goal=Form('past',(goal,))
        except Gap as exc:
            g.w.__dict__.update(before.__dict__)
            from .reading import partial
            goal=partial(subject(main),tail,('purpose:' if functional else 'result:')+str(exc))[0];completed=False
        finally:
            for key,value in previous.items():
                if present[key]:g.w.__dict__[key]=value
                else:g.w.__dict__.pop(key,None)
        if functional:return purpose_content(main,goal),occ
        return Form('because',(qualified(goal,completed),qualified(main,occ))),False
    # Clause connectives share the same recursive decoder. Their native
    # constructors specify scope; only positive factual links admit children.
    if not query:
        connectors=dict(seed.get('clause_connectors',{'if':'if','unless':'unless','before':'before','after':'after','while':'while','when':'while','but':'contrast','although':'contrast','though':'contrast'}))
        temporal_as=not g.w.chronological and low[0]=='as'
        if temporal_as:connectors['as']='while'
        level=0;positions=[];commas=[]
        from .decoding_trace import quotation_regions
        regions=quotation_regions(words)
        def quoted(index):
            # An unbalanced quote is not an owned boundary: leave the whole
            # source to the ordinary quotation path instead of splitting it.
            return regions is None or any(start<index<end for start,end in regions)
        for i,token in enumerate(low):
            if token=='(':level+=1
            elif token==')':level-=1
            elif level==0:
                if token in connectors and not quoted(i):positions.append(i)
                if token==',':commas.append(i)
        if positions:
            # Relative and reduced-purpose clauses own their own connectives.
            # A leading conditional/temporal clause still owns the whole tree.
            structural=[i for i,w in enumerate(low) if w in {'which','who','that','('}]
            if low[0] in {'a','an'} and 'or' in low and 'is' in low and low.index('or')<low.index('is'):structural.append(low.index('or'))
            if structural and min(structural)<positions[0]:
                from .reading import structures
                structured=structures(g,words,text,depth,anchor,decode)
                if structured is not None:return structured
            bounds=[i for i in range(1,positions[0]) if low[i:i+2] in (['used','to'],['used','for'],['used','by']) or low[i]=='for' and low[i+1] in seed.get('gerunds',{})]
            if bounds:
                description=nominal_function(g,words,text,child)
                if description is not None:return description
            i=positions[0];op=connectors[low[i]]
            if i>0 and op=='if' and not g.w.chronological and getattr(g.w,'active_reading',False):
                try:embedded=embedded_interrogative(g,words,i,text,depth)
                except Gap:embedded=None
                if embedded is not None:return embedded
            prior_entities=set(g.w.entities)
            conditional_member=None;member_before=None;conditional_binders=[];conditional_scope=False
            def owned_conditional(node):
                from .reasoning import free_vars
                binders=([(conditional_member,Ref('entity','kind'))] if conditional_member is not None else [])+conditional_binders
                # Keep only binders the decoded condition actually uses. A
                # proposed definite domain that never entered the meaning is
                # not an owner.
                used=(free_vars(node.args[0])
                      if isinstance(node,Form) and node.op=='if' and len(node.args)==2
                      else free_vars(node))
                binders=[(variable,domain) for variable,domain in binders
                         if variable in used]
                if not binders:return node,False
                from .reading import accept_bound_description
                owners=getattr(g.w,'_conditional_operand_owners',None)
                if owners is not None:
                    from .concepts import _ConditionalOperand
                    for _,domain in binders:owners.append(_ConditionalOperand((domain,'constant')))
                # The indefinite is a variable of this conditional, not an
                # entity, a category named "something", or later discourse.
                trial=g.w.fork()
                caller=g.w.fork()
                g.w.__dict__.clear();g.w.__dict__.update(member_before.__dict__)
                accepted=False
                try:
                    for variable,domain in reversed(binders):node=Form('forall',(node,),variable,domain)
                    enclosing=tuple(v for v in getattr(member_before,'conditional_participants',()) if isinstance(v,Var))
                    result=accept_bound_description(g,trial,node,outer_bound=enclosing)
                    accepted=True
                    return result
                finally:
                    if not accepted:
                        g.w.__dict__.clear();g.w.__dict__.update(caller.__dict__)
            owned_postposed=(i>0 and op=='if' and not g.w.chronological
                             and getattr(g.w,'active_reading',False)
                             and not getattr(g.w,'instructional_scope',False))
            if i==0 or owned_postposed:
                if i==0:
                    if not commas:raise Gap('clause_boundary_unresolved')
                    end=commas[0];condition_words=words[1:end];main_words=words[end+1:]
                else:
                    # Surface order does not change the condition's ownership.
                    # Decode the original slices through this same lifecycle;
                    # keep their source offsets and fresh result participants.
                    condition_words=words[i+1:]
                    main_words=words[:i-1] if words[i-1]==',' else words[:i]
                conditional_scope=(op=='if' and not g.w.chronological and getattr(g.w,'active_reading',False)
                        and not getattr(g.w,'instructional_scope',False))
                condition_before=g.w.fork() if conditional_scope else None
                guard_binders=(definite_guard_binders(g,condition_words,text,depth)
                               if conditional_scope else [])
                if conditional_scope and (condition_words[:1] and condition_words[0].lower()=='something'
                        or guard_binders
                        or any(isinstance(v,Var) for v in getattr(g.w,'conditional_participants',()))):
                    member_before=g.w.fork()
                guard_participants_before=('conditional_participants' in g.w.__dict__,g.w.__dict__.get('conditional_participants'))
                guard_domains_before=('_conditional_participant_domains' in g.w.__dict__,g.w.__dict__.get('_conditional_participant_domains'))
                try:
                    if guard_binders:
                        # The definite guard participant is a binder/domain, so the
                        # condition can name it without introducing a witness.
                        g.w.conditional_participants=tuple(v for v,_ in guard_binders)
                        g.w._conditional_participant_domains={v:d for v,d in guard_binders}
                        conditional_binders.extend(guard_binders)
                    if (op=='if' and not g.w.chronological and getattr(g.w,'active_reading',False)
                            and not getattr(g.w,'instructional_scope',False)
                            and condition_words and condition_words[0].lower()=='something'):
                        from .grounding import digest
                        conditional_member=Var('@conditional:'+digest(
                            [g.w.input_id,depth,[str(w) for w in condition_words]])[:16],'any')
                    if op=='if' and getattr(g.w,'instructional_scope',False) and main_words[:1] and main_words[0].lower()=='then':main_words=main_words[1:]
                    previous=g.w.__dict__.get('descriptive_scope');had='descriptive_scope' in g.w.__dict__
                    generic_you=(not g.w.chronological and low[0] in {'when','while','as'} and g.w.speaker is None and g.w.addressee is None and condition_words[:1] and condition_words[0].lower()=='you' and main_words[:1] and main_words[0].lower()=='you')
                    # Exploratory descriptive reading: temporal scope has its own
                    # local participants, independent of a causal/conditional rule.
                    open_temporal=(not g.w.chronological and getattr(g.w,'_decode_scoped_operations',False)
                                   and low[0] in {'when','while'})
                    from .clause_attachments import explicit_past_clause
                    episodic_as=temporal_as and explicit_past_clause(g,condition_words)
                    generic_temporal=(temporal_as and not episodic_as) or generic_you or open_temporal
                    old_generic=g.w.__dict__.get('generic_addressee');had_generic='generic_addressee' in g.w.__dict__
                    generic_rule=(op in {'if','unless'} and not g.w.chronological and not prior_entities
                                  and not getattr(g.w,'instructional_scope',False) and g.w.speaker is None and g.w.addressee is None)
                    prior_rule=g.w.__dict__.get('generic_condition_scope');had_rule='generic_condition_scope' in g.w.__dict__
                    if generic_temporal or generic_rule or episodic_as:g.w.descriptive_scope=True
                    if generic_rule:g.w.generic_condition_scope=True
                    if generic_you:g.w.generic_addressee=True
                    try:
                        # Cataphora: the explicitly named matrix subject is a
                        # local candidate, not the prior sentence's recency focus.
                        if generic_temporal and condition_words and condition_words[0].lower()=='it':
                            main,mo=scoped_child(g,decode,main_words,anchor,'matrix',no_witness=True)
                            controller=controlled_subject(main)
                            if isinstance(controller,Ref) and controller.sort=='kind' and g.w.compatibility(controller,'person') is not True:
                                old=g.w.bound_refs.get('\0local_subject');g.w.bound_refs['\0local_subject']=controller
                                try:
                                    condition,co=scoped_child(g,decode,['\0local_subject']+condition_words[1:],None,'temporal_condition',no_witness=True)
                                    if open_temporal and isinstance(condition,Atom) and controller in dict(condition.roles).values():
                                        g.w.interpretation_refs.append('conditional_participant:'+controller.name)
                                finally:
                                    if old is None:g.w.bound_refs.pop('\0local_subject',None)
                                    else:g.w.bound_refs['\0local_subject']=old
                            else:
                                from .reading import partial
                                condition,co=partial(None,condition_words,'temporal_antecedent_unresolved')
                        else:
                            prior_child=g.w.__dict__.get('_decode_clause_owner')
                            prior_scope=g.w.__dict__.get('_conditional_participant_scope')
                            prior_member=dict(g.w.bound_refs) if conditional_member is not None else None
                            if conditional_member is not None:
                                g.w.bound_refs[condition_words[0]]=conditional_member
                            if op=='if' and getattr(g.w,'active_reading',False):
                                g.w._decode_clause_owner=tuple(condition_words)
                                if (member_before is not None and (conditional_member is not None
                                        or any(isinstance(v,Var) for v in getattr(g.w,'conditional_participants',())))):
                                    g.w._conditional_participant_scope=('guard',depth,tuple(map(str,condition_words)))
                                else:
                                    # A generic kind-level operational antecedent
                                    # keeps its existing contract. An enclosing
                                    # consequent cannot lend it existential scope.
                                    g.w.__dict__.pop('_conditional_participant_scope',None)
                            try:
                                condition,co=scoped_child(g,decode,condition_words,None,'condition',
                                                          no_witness=generic_temporal or conditional_scope or episodic_as)
                            finally:
                                if prior_member is not None:g.w.bound_refs=prior_member
                                if prior_child is None:g.w.__dict__.pop('_decode_clause_owner',None)
                                else:g.w._decode_clause_owner=prior_child
                                if prior_scope is None:g.w.__dict__.pop('_conditional_participant_scope',None)
                                else:g.w._conditional_participant_scope=prior_scope
                            # Positive native argument binders are available to
                            # this implication's consequent. Negative and modal
                            # scopes retain their existential inside that scope.
                            # Each domain remains explicit; no witness is chosen.
                            if (member_before is None and condition_before is not None and not co
                                    and isinstance(condition,Form) and condition.op=='exists'
                                    and isinstance(condition.var,Var)
                                    and condition.var.name.startswith('@argument:')):
                                # Separately introduced positive arguments belong
                                # to this condition even without a prior untyped
                                # member. They are not new matrix witnesses or
                                # equal-named kind labels.
                                member_before=condition_before
                            while (member_before is not None and not co and isinstance(condition,Form)
                                    and condition.op=='exists' and isinstance(condition.var,Var)
                                    and condition.var.name.startswith('@argument:')):
                                conditional_binders.append((condition.var,condition.domain))
                                condition=condition.args[0]
                            def consequence(condition,co):
                                # An open action exposes participant identities locally.
                                # Only explicit references may bind its consequence;
                                # another indefinite noun is not the same participant.
                                local=()
                                bound_members={v for v,_ in conditional_binders}|({conditional_member} if conditional_member is not None else set())
                                if (op=='if' or open_temporal) and not co and not g.w.chronological and isinstance(condition,Atom) and (condition.predicate=='unresolved_action' or condition.predicate in seed['frames'] or getattr(g.w,'_decode_scoped_operations',False) and condition.predicate=='unresolved_property'):
                                    # Known and open actions share the same local participant scope.
                                    # Scalar arguments stay in the exact condition,
                                    # but are not discourse participants. Requiring
                                    # them to be entities erased every other local
                                    # owner and prevented ordinary value-bearing
                                    # descriptions from teaching a conditional.
                                    values=tuple(v for k,v in condition.roles if k!='surface'
                                                 and k not in seed['frames'].get(condition.predicate,{}).get('constant_roles',{})
                                                 and not isinstance(v,Number))
                                    if (all(isinstance(v,Ref) and v.sort=='kind' or v in bound_members for v in values)
                                            and len(set(values))==len(values)):local=values
                                if (op=='if' and not co and not local and not g.w.chronological
                                        and getattr(g.w,'active_reading',False)):
                                    # All competing bearers remain local; neither
                                    # negation nor modality asserts its guarded body.
                                    bearers=property_condition_bearers(condition)
                                    if bearers and all(isinstance(v,Ref) and v.sort=='kind'
                                            or v in bound_members for v in bearers):
                                        local=tuple(sorted(bearers,key=repr))
                                if op=='if' and not co and not local and not g.w.chronological and getattr(g.w,'active_reading',False):
                                    from .concepts import guarded_action_view
                                    view=guarded_action_view(condition)
                                    if view is not None and view['context_guard'] is not None:
                                        # Keep every explicit participant available
                                        # to the existing ambiguity checks. A BY
                                        # operand competes as a referent without
                                        # becoming an agent of the unknown action.
                                        body=condition
                                        while isinstance(body,Atom) and body.predicate=='unresolved_fragment':
                                            body=dict(body.roles)['content']
                                        values=[]
                                        for role,value in dict(body.roles).items():
                                            if role=='surface':continue
                                            if role=='attachment' and isinstance(value,Atom) and value.predicate=='marked_argument':
                                                value=dict(value.roles)['value']
                                            values.append(value)
                                        values=tuple(values)
                                        if (all(isinstance(v,Atom) or isinstance(v,Ref) and v.sort=='kind' for v in values)
                                                and len(set(values))==len(values)):local=values
                                if op=='if' and not co and getattr(g.w,'instructional_scope',False):
                                    local=tuple(sorted(set(local)|instructional_participants(g.w,condition),key=repr))
                                hidden_arguments=conditional_scope and scoped_condition_arguments(condition)
                                if hidden_arguments and not local:
                                    # A modal/negative argument stays under its
                                    # binder. The separately owned controller can
                                    # still be referenced; the hidden member cannot
                                    # become a kind constant or borrow old focus.
                                    controller=controlled_subject(condition)
                                    if isinstance(controller,Ref) and controller.sort=='kind' or controller==conditional_member and controller is not None:
                                        local=(controller,)
                                prior=g.w.__dict__.get('conditional_participants');had_local='conditional_participants' in g.w.__dict__
                                if local or conditional_member is not None or conditional_binders or hidden_arguments:
                                    # Every owned binder is available to the consequent,
                                    # not only the participants discovered in the guard
                                    # surface. Otherwise a bound guard domain is lost
                                    # exactly when its nominal is not repeated.
                                    g.w.conditional_participants=tuple(dict.fromkeys(
                                        (*local,*(v for v,_ in conditional_binders),
                                         *((conditional_member,) if conditional_member is not None else ()))))
                                prior_reference_scope=g.w.__dict__.get('_conditional_reference_scope')
                                if conditional_member is not None or conditional_binders or hidden_arguments:g.w._conditional_reference_scope=True
                                prior_generic_scope=g.w.__dict__.get('generic_condition_scope');had_generic_scope='generic_condition_scope' in g.w.__dict__
                                if hidden_arguments:g.w.generic_condition_scope=False
                                prior_domains=g.w.__dict__.get('_conditional_participant_domains')
                                g.w._conditional_participant_domains={**(prior_domains or {}),**dict(conditional_binders)}
                                prior_scope=g.w.__dict__.get('_conditional_participant_scope')
                                if conditional_scope:
                                    g.w._conditional_participant_scope=('result',depth,tuple(map(str,condition_words)))
                                # An explicitly retained controller is a source-local
                                # possessive candidate, even while the predicate and
                                # its quantity-bearing operand are unresolved.
                                prior_owner=g.w.__dict__.get('native_operand_owner');had_owner='native_operand_owner' in g.w.__dict__
                                prior_candidates=g.w.__dict__.get('native_operand_candidates');had_candidates='native_operand_candidates' in g.w.__dict__
                                if getattr(g.w,'active_reading',False) and not g.w.chronological and main_words and main_words[0].lower()=='its':
                                    controller=controlled_subject(condition)
                                    if controller is not None:
                                        g.w.native_operand_owner=controller
                                        # Keep other direct source participants as
                                        # alternatives, not just the preferred subject.
                                        # Numbers, predicates and embedded propositions
                                        # are not new candidate individuals.
                                        body=condition
                                        while isinstance(body,Atom) and body.predicate=='qualified':body=dict(body.roles)['content']
                                        from .grounding import conceptual_operand
                                        from .transitions import role_types
                                        roles=dict(body.roles) if isinstance(body,Atom) else {}
                                        spec=seed['frames'].get(body.predicate,{}) if isinstance(body,Atom) else {}
                                        types=role_types(spec) if spec else {}
                                        candidates=[v for k,v in roles.items() if k not in spec.get('constant_roles',{})
                                                    and k not in spec.get('category_roles',{}) and types.get(k,'entity')!='meaning'
                                                    and (isinstance(v,Ref) and v.sort in {'kind','entity'} or isinstance(v,Atom) and conceptual_operand(g.w,v))]
                                        g.w.native_operand_candidates=tuple(dict.fromkeys((controller,*candidates)))
                                prior_operands=g.w.__dict__.get('_conditional_operand_owners')
                                if op=='if' and local:g.w._conditional_operand_owners=[]
                                try:
                                    directive=(directive_consequence(g,main_words,text)
                                               if op=='if' and not co else None)
                                    if directive is not None:main,mo=directive
                                    else:main,mo=scoped_child(g,decode,main_words,anchor,'matrix',
                                                        no_witness=generic_temporal or conditional_scope or episodic_as or bool(local))
                                    if op=='if' and local and not mo:
                                        from .concepts import record_conditional_operands,_ConditionalOperand
                                        record_conditional_operands(g.w,condition,main,g.w._conditional_operand_owners)
                                        if prior_operands is not None:
                                            # Inner guard occurrences establish their
                                            # own scope. Carry exact outer lineage
                                            # into bound inner result occurrences;
                                            # a fresh inner result remains fresh.
                                            lineage={}
                                            for participant in local:
                                                if not isinstance(participant,Ref) or participant.sort!='kind':continue
                                                mode=next((mode for value,mode in reversed(prior_operands)
                                                           if value is participant),'open')
                                                if mode=='fresh':mode='constant'
                                                lineage[participant]=mode
                                                prior_operands.append(_ConditionalOperand((participant,mode)))
                                            for value,mode in g.w._conditional_operand_owners:
                                                inherited=lineage.get(value,'open') if mode=='bound' else mode
                                                prior_operands.append(_ConditionalOperand((value,inherited)))
                                finally:
                                    if prior_operands is None:g.w.__dict__.pop('_conditional_operand_owners',None)
                                    else:g.w._conditional_operand_owners=prior_operands
                                    if had_local:g.w.conditional_participants=prior
                                    else:g.w.__dict__.pop('conditional_participants',None)
                                    if prior_reference_scope is None:g.w.__dict__.pop('_conditional_reference_scope',None)
                                    else:g.w._conditional_reference_scope=prior_reference_scope
                                    if had_generic_scope:g.w.generic_condition_scope=prior_generic_scope
                                    else:g.w.__dict__.pop('generic_condition_scope',None)
                                    if prior_domains is None:g.w.__dict__.pop('_conditional_participant_domains',None)
                                    else:g.w._conditional_participant_domains=prior_domains
                                    if prior_scope is None:g.w.__dict__.pop('_conditional_participant_scope',None)
                                    else:g.w._conditional_participant_scope=prior_scope
                                    if had_owner:g.w.native_operand_owner=prior_owner
                                    else:g.w.__dict__.pop('native_operand_owner',None)
                                    if had_candidates:g.w.native_operand_candidates=prior_candidates
                                    else:g.w.__dict__.pop('native_operand_candidates',None)
                                return main,mo
                            choices=(g.w.active_attention._interpretation_candidates(condition)
                                     if op=='if' and not co and getattr(g.w,'active_reading',False) else ())
                            if choices:
                                # Each guard owns its own consequence binding. Keep
                                # complete IF alternatives; a shared ambiguous guard
                                # cannot provide one unqualified set of participants.
                                before=g.w.fork();branches=[];refs=list(before.interpretation_refs)
                                try:
                                    for _,guard in choices:
                                        g.w.__dict__.clear();g.w.__dict__.update(before.fork().__dict__)
                                        main,mo=consequence(guard,False)
                                        if (g.w.entities!=before.entities or g.w.claims!=before.claims
                                                or g.w.history!=before.history or g.w.events!=before.events
                                                or g.w.seed!=before.seed):
                                            raise Gap('conditional_branch_effect_unresolved')
                                        branches.append(Form('if',(guard,Form('past',(main,)) if mo else main)))
                                        refs.extend(g.w.interpretation_refs)
                                finally:
                                    g.w.__dict__.clear();g.w.__dict__.update(before.__dict__)
                                # Root-bound receipts distinguish the separately
                                # constructed consequences without exporting trials.
                                g.w.interpretation_refs=list(dict.fromkeys(refs))
                                surface=(words[0].source[words[0].start:words[-1].end]
                                         if all(hasattr(w,'source') and w.source==words[0].source for w in words)
                                         else ' '.join(words))
                                return owned_conditional(atom('unresolved_fragment',surface=surface,
                                            reason='interpretation_alternatives',content=Form('or',tuple(branches))))
                            main,mo=consequence(condition,co)
                    finally:
                        if had:g.w.descriptive_scope=previous
                        else:g.w.__dict__.pop('descriptive_scope',None)
                        if had_generic:g.w.generic_addressee=old_generic
                        else:g.w.__dict__.pop('generic_addressee',None)
                        if had_rule:g.w.generic_condition_scope=prior_rule
                        else:g.w.__dict__.pop('generic_condition_scope',None)
                    if generic_temporal:
                        if co or mo or set(g.w.entities)!=prior_entities:raise Gap('generic_temporal_scope_unresolved')
                        g.w.interpretation_refs.append('generic_temporal_association:causality_unasserted')
                        return Form('generic',(Form('while',(qualified(main),qualified(condition))),)),False
                    if episodic_as:
                        # Explicit past AS prose asserts its two descriptions,
                        # while the connective may be temporal or explanatory.
                        # Keep their native tense/negation and leave the exact
                        # relation open; do not misclassify the history as a
                        # nonfactive generic rule or invent a causal law.
                        from .reading import open_attachment
                        relation=open_attachment(None,words,'episodic_as_relation_open',marker='as')
                        return Form('and',(qualified(main,mo),qualified(condition,co),relation)),False
                finally:
                    # Guard binders are local to this conditional source.
                    # Restore the caller's world on every return path.
                    present,value=guard_participants_before
                    if present:g.w.conditional_participants=value
                    else:g.w.__dict__.pop('conditional_participants',None)
                    present,value=guard_domains_before
                    if present:g.w._conditional_participant_domains=value
                    else:g.w.__dict__.pop('_conditional_participant_domains',None)
            else:
                main_words=words[:i-1] if words[i-1]==',' else words[:i]
                generic_exception=(op=='unless' and not g.w.chronological and not prior_entities
                                   and not getattr(g.w,'instructional_scope',False) and g.w.speaker is None and g.w.addressee is None)
                prior_exception_scope=g.w.__dict__.get('descriptive_scope');had_exception_scope='descriptive_scope' in g.w.__dict__
                if generic_exception:g.w.descriptive_scope=True
                try:main,mo=child(main_words)
                finally:
                    if had_exception_scope:g.w.descriptive_scope=prior_exception_scope
                    else:g.w.__dict__.pop('descriptive_scope',None)
                generic_when=(not g.w.chronological and low[i]=='when' and isinstance(main,Atom)
                              and main.predicate=='happen' and isinstance(dict(main.roles).get('subject'),Ref)
                              and dict(main.roles)['subject'].sort=='kind')
                local_controller=controlled_subject(main)
                open_temporal=(not g.w.chronological and getattr(g.w,'_decode_scoped_operations',False)
                               and low[i] in {'when','while'} and not mo and isinstance(local_controller,Ref)
                               and local_controller.sort=='kind' and isinstance(main,Atom))
                generic_when=generic_when or open_temporal
                prior_scope=g.w.__dict__.get('descriptive_scope');had_scope='descriptive_scope' in g.w.__dict__
                if generic_when or generic_exception:g.w.descriptive_scope=True
                prior_local=g.w.__dict__.get('conditional_participants');had_local='conditional_participants' in g.w.__dict__
                if op=='if' and not mo and getattr(g.w,'instructional_scope',False):
                    g.w.conditional_participants=tuple(sorted(instructional_participants(g.w,main),key=repr))
                elif open_temporal:
                    local=instructional_participants(g.w,main)|{local_controller}
                    g.w.conditional_participants=tuple(sorted(local,key=repr))
                # Contrast may omit the controller and repeat the matrix
                # modal implicitly. Keep the actual modality/scope alternatives
                # and use the existing native antecedent resolver for objects.
                tail=words[i+1:];owner=None;shared_ellipsis=False
                matrix=main.args[0] if isinstance(main,Form) and main.op=='not' else main
                modal_root=(isinstance(matrix,Atom) and matrix.predicate=='modal_unspecified' or
                    isinstance(matrix,Form) and matrix.op in {'capable','permitted','possible','obligatory','necessary'})
                local_modal=op=='contrast' and not mo and modal_root and controlled_subject(main) is not None
                if local_modal and tail:
                    if tail[0].lower() in seed['modal_forms']:
                        owner=controlled_subject(main)
                    elif len(tail)>1 and tail[0].lower()=='not' and tail[1].lower() in g.w.forms:
                        forms=[w for w in low[:i] if w in seed['modal_forms']]
                        if len(forms)==1:
                            owner=controlled_subject(main);tail=[forms[0]]+tail;shared_ellipsis=True
                if (op=='contrast' and not mo and not modal_root and not scope_root(main) and tail
                        and tail[0].lower() in g.w.forms and getattr(g.w,'active_reading',False)):
                    owner=controlled_subject(main)
                prior_semantic=g.w.__dict__.get('semantic_antecedents');had_semantic='semantic_antecedents' in g.w.__dict__
                if local_modal:
                    # Only conceptual plural operands license this local
                    # extension; singular scene witnesses are not 'them'.
                    from .grounding import atoms
                    referents={v for a in atoms(main) for role,v in a.roles if role=='object' and isinstance(v,Ref)}
                    if referents and all(r.sort=='kind' for r in referents):g.w.semantic_antecedents=main
                try:
                    nominal=tail[1].lower() if len(tail)==2 and tail[0].lower()=='the' else None
                    event_kind=seed.get('eventive_nominals',{}).get(nominal)
                    if op=='after' and not query and g.w.chronological and event_kind:
                        candidates=g.w.candidates(nominal)
                        if candidates:
                            ref=g.w.defer(candidates,nominal,event_kind)
                            if g.w.compatibility(ref,event_kind) is not True:raise Gap('temporal_anchor_kind_unresolved')
                        else:ref=g.w.introduce(nominal,event_kind,text=text)
                        condition,co=atom('happen',subject=ref),False
                    elif open_temporal and len(g.w.conditional_participants)==1 and tail and tail[0].lower().endswith('ed') and (len(tail)==1 or tail[1].lower()=='by'):
                        # Reduced participial adjunct: the source's matrix
                        # owns the implicit subject and omitted copula. The
                        # native predicate decoder still distinguishes a state
                        # from a candidate passive; no agent is fabricated.
                        condition,co=scoped_child(g,decode,['is']+tail,local_controller,'condition',no_witness=True)
                        g.w.interpretation_refs.append('conditional_participant:'+local_controller.name)
                        g.w.interpretation_refs.append('scope:implicit_temporal_predication')
                    else:condition,co=scoped_child(g,decode,tail,owner,'condition',no_witness=generic_when or generic_exception)
                finally:
                    if had_semantic:g.w.semantic_antecedents=prior_semantic
                    else:g.w.__dict__.pop('semantic_antecedents',None)
                    if had_local:g.w.conditional_participants=prior_local
                    else:g.w.__dict__.pop('conditional_participants',None)
                    if had_scope:g.w.descriptive_scope=prior_scope
                    else:g.w.__dict__.pop('descriptive_scope',None)
                # Ellipsis shares the original modal sense, not the polarity.
                # Only group a single positive modal and its explicit negative
                # continuation; repeated independent modals remain independent.
                if shared_ellipsis and not co and all(isinstance(n,Atom) and n.predicate=='modal_unspecified' for n in (main,condition)):
                    a,b=dict(main.roles),dict(condition.roles)
                    if a['form']==b['form'] and not a.get('negated') and b.get('negated'):
                        from .grounding import digest
                        key=digest([g.w.input_id,'shared_modal',encode_meaning(main),encode_meaning(condition)])
                        lesson=g.w.modal_senses.get(key)
                        if lesson:
                            g.w.interpretation_refs.append(lesson['id'])
                            sense=lesson['sense'];main=Form(sense,(a['content'],))
                            condition=Form('not',(Form(sense,(b['content'],)),)) if lesson['scope']=='outer' else Form(sense,(Form('not',(b['content'],)),))
                        else:
                            main=atom('modal_unspecified',**a,shared=key)
                            condition=atom('modal_unspecified',**b,shared=key)
                if generic_when:
                    if co or mo or set(g.w.entities)!=prior_entities:raise Gap('generic_condition_scope_unresolved')
                    return Form('generic',(Form('while',(main,condition)),)),False
            if op in {'if','unless','while','before'}:
                if set(g.w.entities)!=prior_entities:raise Gap('scoped_clause_witness_unresolved')
                # Antecedents and temporal descriptions are not occurrences.
                # Qualified terms retain the source's grammatical aspect.
                a=qualified(main,mo);b=qualified(condition,co)
                if op in {'if','unless'}:
                    # Both guard operators own the condition first. Neither
                    # branch asserts an occurrence or an exception outcome.
                    a=Form('past',(main,)) if mo else main;b=Form('past',(condition,)) if co else condition
                    return owned_conditional(Form(op,(b,a)))
                return Form(op,(a,b)),False
            def factual(n):
                return not scope_root(n) or isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate in {'state','isa','in','has'}
            if op!='contrast' and (not factual(main) or not factual(condition)):raise Gap('clause_scope_unresolved')
            return Form(op,(qualified(main,mo),qualified(condition,co))),False
    if not query and not g.w.chronological:
        # An immediately delimited propositional complement belongs to its
        # registered predicate before THAT can be read as a root relative.
        # The ordinary frame decoder selects the actual valency (including
        # nominal/propositional variants) and retains all embedded scope.
        start=1 if anchor is None else 0
        marked=any(low[i] in g.w.forms and low[i+1]=='that'
                   for i in range(start,len(low)-1))
        if marked:
            trial=g.w.fork();gg=type(g)(trial)
            try:
                n,o=(gg.clause(words,text) if anchor is None
                     else gg.anchored(anchor,words,text))
                from .grounding import atoms
                if any(any(kind=='meaning' and isinstance(dict(a.roles).get(role),(Atom,Form,Var))
                           for role,kind in trial.seed['frames'].get(a.predicate,{}).get('roles',{}).items())
                       for a in atoms(n)):
                    g.w.__dict__.update(trial.__dict__);return n,o
            except Gap as exc:
                from .grounding import blocking_gap
                if blocking_gap(exc):raise
    if not query and anchor is None and not g.w.chronological:
        # An explicit controller + complement delimiter owns intervening
        # relative syntax. Try the same frame decoder before a root-relative
        # split; commit only a typed, single native controller reading.
        relatives=[i for i,w in enumerate(low) if w in {'who','which','that'}]
        owners=[(i,spec) for i,w in enumerate(low) for spec in seed.get('complement_operators',{}).values()
                if w in spec['forms'] and spec['content']=='controlled_clause' and i>0]
        open_owner=relatives and any(i<min(relatives)<j for i in g.open_clause_cuts(words) for j in range(i+1,len(low)) if low[j]=='to')
        if relatives and (any(i<min(relatives)<j for i,spec in owners for j in range(i+1,len(low)) if low[j] in spec.get('marker',())) or open_owner):
            trial=g.w.fork();gg=type(g)(trial)
            try:
                n,o=gg.clause(words,text)
                from .grounding import atoms
                if any(a.predicate in {spec['relation'] for _,spec in owners} or a.predicate=='unresolved_action' and 'content' in dict(a.roles) for a in atoms(n)):
                    g.w.__dict__.update(trial.__dict__);return n,o
            except Gap as exc:
                if str(exc) in {'ambiguous_reference','binding_budget','clause_meaning_ambiguous'}:raise
    # Ellipsis can share a matrix predicate while each argument retains its
    # own controlled purpose: [use water to cool X] and [energy to heat X].
    # Recover the omitted predicate from its native one-operand contract;
    # never flatten the objects and purposes into independent collections.
    # Both children still pass through the ordinary scoped constructor.
    matrix=next((i for i,w in enumerate(low) if w in g.w.forms),None)
    if matrix is not None and (matrix>0 or anchor is not None):
        spec=seed['frames'][g.w.forms[low[matrix]]]
        one_role=(len(spec.get('pattern',()))==1 and isinstance(spec['pattern'][0],str)
                  and spec['pattern'][0] in spec.get('roles',{}))
        prefix_owned=any(w in seed['modal_forms'] or w in seed['intent_forms']
                         or w in {'not','if','unless'} for w in low[:matrix])
        if one_role and not prefix_owned:
            for split in range(matrix+2,len(words)-2):
                if low[split] not in {'and','or',','}:continue
                left=words[:split-1] if words[split-1]==',' else words[:split]
                right=words[split+1:]
                if right[:1] and right[0].lower()=='and':right=right[1:]
                if not right:continue
                if right[0].lower() in set(g.w.forms)|{'is','are','was','were','has','have','had'}:continue
                def purpose_boundary(span):
                    return next((j for j in range(1,len(span)-1)
                                 if span[j].lower()=='to' and controlled_predicate_start(g,span[j+1])),None)
                lb=purpose_boundary(left[matrix+1:]);rb=purpose_boundary(right)
                if lb is None or rb is None or ',' in right[:rb]:continue
                if any(w.lower() in g.w.forms or w.lower() in {'is','are','was','were','has','have','had'}
                       for w in right[:rb]):continue
                trial=g.w.fork();gg=type(g)(trial)
                try:
                    a,ao=compose(gg,left,text,query,depth+1,anchor) or (
                        gg.anchored(anchor,left,text,query) if anchor is not None else gg.clause(left,text,query))
                    owner=controlled_subject(a)
                    if owner is None:continue
                    shared=[words[matrix]]+right
                    b,bo=compose(gg,shared,text,query,depth+1,owner) or gg.anchored(owner,shared,text,query)
                    if low[split]=='or':
                        if set(trial.entities)!=set(g.w.entities):raise Gap('disjunctive_witness_unresolved')
                        result=Form('or',(qualified(a,ao),qualified(b,bo))),False
                    else:
                        from .reading import conjunction
                        result=conjunction((a,ao),(b,bo))
                    g.w.__dict__.update(trial.__dict__)
                    return result
                except Gap as exc:
                    from .grounding import blocking_gap
                    if blocking_gap(exc):raise
    # A delimited direct object list belongs to the same open matrix even
    # before its action has a taught meaning. Do not force a nominal member
    # through the independent-clause decoder merely because it is unfamiliar.
    # Actual finite clauses, force markers and separately introduced subjects
    # keep the ordinary coordination path and its competing source scopes.
    if (not query and anchor is None and not g.w.chronological
            and getattr(g.w,'active_reading',False) and ',' in low and 'and' in low
            and len(words)<=96 and not set(low)&{'not','never','if','unless','when','while','because','but',';', '"'}):
        from .language import ARTICLE,BE,HAVE,AUX,PRONOUN
        from .grounding import constraints,atoms
        first_join=min(i for i,w in enumerate(low) if w in {',','and'})
        boundaries=[i for i in g.open_clause_cuts(words) if i<first_join
                    and low[i] not in g.w.forms and low[i+1:i+2] and low[i+1] in ARTICLE]
        finite=BE|HAVE|AUX|set(seed['modal_forms'])
        finite_positions=[i for i,w in enumerate(low) if w in finite or
            w in g.w.forms and w not in seed['kinds'] and
            not (i>0 and low[i-1] in {',','and'} and (i+1==len(low) or low[i+1] in {',','and'}))]
        independent=any(low[i+1] in PRONOUN or words[i+1][:1].isupper()
                        for i in range(first_join,len(low)-1) if low[i] in {',','and'})
        if boundaries and not finite_positions and not independent:
            trial=g.w.fork();gg=type(g)(trial)
            try:
                try:node,occ=gg.clause(words,text)
                except Gap as failure:
                    if str(failure)!='clause_meaning_ambiguous':raise
                    # The article delimits the unknown matrix's nominal
                    # argument even when another speculative clause trial
                    # introduced an unsupported scene individual. Reconstruct
                    # only these explicit boundaries with conceptual owners;
                    # preserve every admissible alternative transactionally.
                    from .reading import owned_event_operand
                    from .grounding import select_interpretation
                    candidates=[];failures=[]
                    for boundary in boundaries:
                        if set(low[:boundary])&{'no','none','every','each','all','some','any','neither'}:continue
                        branch=g.w.fork();bg=type(g)(branch)
                        try:
                            owner=owned_event_operand(bg,words[:boundary],text)
                            n,o=bg.anchored(owner,words[boundary:],text)
                            if (not o and branch.entities==g.w.entities and branch.claims==g.w.claims
                                    and branch.events==g.w.events and branch.history==g.w.history
                                    and constraints(branch,n)):
                                candidates.append((n,o,branch))
                        except Gap as exc:failures.append(exc)
                    node,occ=select_interpretation(trial,candidates,failures,
                        missing='owned_nominal_matrix_unresolved',ambiguous='owned_nominal_matrix_ambiguous',
                        source_text=text,retain_clause=True)
                core=node
                if isinstance(core,Atom) and core.predicate=='unresolved_fragment':
                    fields=dict(core.roles)
                    core=fields.get('preference') if fields.get('reason')=='native_clause_alternatives' else None
                fields=dict(core.roles) if isinstance(core,Atom) else {}
                operand=fields.get('object')
                if (not occ and isinstance(core,Atom) and core.predicate=='unresolved_action'
                        and isinstance(operand,Atom)
                        and (operand.predicate=='collection' or operand.predicate=='restricted'
                             and any(a.predicate=='unresolved_fragment' and
                                     dict(a.roles).get('owner_scope')=='enclosing_nominal'
                                     for a in atoms(operand)))
                        and trial.entities==g.w.entities and trial.claims==g.w.claims
                        and trial.events==g.w.events and trial.history==g.w.history
                        and constraints(trial,node)):
                    g.w.__dict__.update(trial.__dict__)
                    return node,False
            except Gap:pass
    if not query:
        from .reading import structures
        structured=structures(g,words,text,depth,anchor,decode)
        if structured is not None:return structured
    if not query and anchor is None and not g.w.chronological:
        # Generic causation is type knowledge, not an actual event or a
        # universally executable law. The same graph and link algebra is used.
        for i in range(1,len(words)-1):
            reverse=low[i:i+3] in (['is','caused','by'],['are','caused','by'])
            if not reverse and low[i] not in {'cause','causes'}:continue
            descriptor=seed.get('relational_descriptors',{}).get(g.singular(low[i]))
            pattern=descriptor.get('pattern',()) if descriptor else ()
            if not reverse and pattern and isinstance(pattern[0],list) and low[i+1] in pattern[0]:continue
            # A typed result-state complement is owned by the native operator,
            # not a kind-to-kind causal description of an opaque noun phrase.
            if not reverse and low[-1] in seed['properties']:continue
            j=i+3 if reverse else i+1
            if j>=len(words):raise Gap('cause_argument_unresolved')
            # No conversion of named individuals or pronouns into kinds.
            if low[0] in {'he','she','it','they'} or any(e.display and e.label==' '.join(low[:i]) for e in g.w.entities.values()):continue
            if i>1 and all(w[:1].isupper() for w in words[:i]):continue
            trial=g.w.fork();gg=type(g)(trial)
            try:a=gg.np(words[:i],text,as_kind=True);b=gg.np(words[j:],text,as_kind=True)
            except Gap:continue
            source,target=(b,a) if reverse else (a,b)
            def eventlike(value):
                return any(trial.compatibility(value,k) is True for k in ('event','process'))
            if not eventlike(target):
                # The affected noun may denote a created object, a changed
                # state, or an event. A causal frame cannot choose among them.
                from .reading import partial
                effect,_=partial(target,words[:i] if reverse else words[j:],'nominal_causal_effect')
            else:effect=atom('happen',subject=target)
            factor=atom('happen',subject=source) if eventlike(source) else atom('factor',content=source)
            g.w.__dict__.update(trial.__dict__);g.w.focus=target
            return Form('generic',(Form('because',(effect,factor)),)),False
    # Source connectors have scope over full clauses. Left-first discourse,
    # cause-first admission. Recursive arguments remain structured meanings.
    connectors=seed.get('causal_connectors',[{'tokens':['because'],'cause_side':'right','cause_operand':'clause'}])
    links=[(i,spec) for i in range(1,len(words)) for spec in connectors
           if low[i:i+len(spec['tokens'])]==spec['tokens']
           and (not spec.get('comma_before') or low[i-1]==',')]
    if links and not query:
        i,link=min(links,key=lambda row:(row[0],-len(row[1]['tokens'])))
        j=i+len(link['tokens']);left=words[:i-1] if words[i-1]==',' else words[:i]
        if not left or j>=len(words):raise Gap('cause_argument_unresolved')
        a,ao=scoped_child(g,decode,left,anchor,'cause' if link['cause_side']=='left' else 'effect')
        from .language import unresolved
        if unresolved(a) and link['cause_operand']=='clause' and not independent_child(words[j:]):
            from .reading import partial
            b,bo=partial(None,words[j:],'dependent_cause_unresolved')
        elif link['cause_operand']=='nominal':
            before=g.w.fork()
            try:
                label=' '.join(w.lower() for w in words[j:]).removeprefix('the ')
                value=g.np(words[j:],text,concept=True,as_kind=not g.w.candidates(label),allow_new=False,allow_label=True)
                eventlike=any(g.w.compatibility(value,k) is True for k in ('event','process'))
                b=atom('happen',subject=value) if eventlike else atom('factor',content=value)
                bo=False
            except Gap as exc:
                g.w.__dict__.update(before.__dict__)
                from .reading import open_attachment
                b,bo=open_attachment(None,words[j:],'nominal_cause:'+str(exc)),False
        else:
            previous=getattr(g.w,'generic_antecedents',None)
            g.w.generic_antecedents=participant_kinds(g.w,a)
            try:b,bo=scoped_child(g,decode,words[j:],None,'effect' if link['cause_side']=='left' else 'cause')
            finally:
                if previous is None:g.w.__dict__.pop('generic_antecedents',None)
                else:g.w.generic_antecedents=previous
        # An explicit explanation may explain a scoped inability or belief.
        # The situation compiler keeps those children scoped.
        effect,cause=((b,bo),(a,ao)) if link['cause_side']=='left' else ((a,ao),(b,bo))
        return Form('because',(qualified(*effect),qualified(*cause))),False
    if not query and not g.w.chronological and anchor is None:
        # A controller owns its affected nominal up to the infinitival
        # delimiter. A coordinated patient must not become two root clauses.
        # Try the normal clause decoder and accept only a native controlled
        # effect that actually contains the coordinated operand.
        from .grounding import atoms
        from .language import unresolved
        for i in range(1,len(low)-2):
            specs=[spec for spec in seed.get('complement_operators',{}).values()
                   if spec['content']=='controlled_clause' and low[i] in spec['forms']]
            if not specs:continue
            markers={m for spec in specs for m in spec.get('marker',())}
            bounds=[j for j in range(i+2,len(low)-1) if low[j] in markers]
            if len(bounds)!=1 or not any(w in {'and','or'} for w in low[i+1:bounds[0]]):continue
            trial=g.w.fork();gg=type(g)(trial)
            try:
                node,occ=gg.clause(words,text)
                if (not occ and not unresolved(node) and isinstance(node,Atom)
                        and node.predicate in {spec['relation'] for spec in specs}
                        and any(a.predicate in {'collection','alternatives'} for a in atoms(dict(node.roles).get('effect')))):
                    g.w.__dict__.update(trial.__dict__);return node,False
            except Gap as exc:
                if str(exc) in {'ambiguous_reference','binding_budget','clause_meaning_ambiguous'}:raise
    if not query:
        if 'and' in low and 'or' in low:raise Gap('coordination_scope_ambiguous')
        finite={'is','are','was','were','has','have'}|set(g.w.forms)|set(seed['modal_forms'])
        for i in range(1,len(words)-1):
            if low[i] not in {'and','or'}:continue
            right=words[i+1:]; shared=low[i+1] in finite
            if not shared and len(right)>1 and re.fullmatch(r'[a-z]+(?:ed|s)',low[i+1]) and (low[i+2] in {'a','an','the','he','she','it','him','her'} or right[1][:1].isupper()):shared=True
            if not shared and not any(w in finite for w in low[i+2:]) and not g.open_clause_cuts(right):
                # A comma + positive connective can delimit a full operand
                # even when an unfamiliar verb's arguments have no grounded
                # nominal type. Boundary evidence is not a predicate binding.
                if not (low[i]=='and' and words[i-1]==',' and anchor is None and
                        independent_child(right) and any(
                            re.fullmatch(r'[a-z]+(?:s|ed)',low[i+1+j]) and
                            g.nominal_boundary(right[:j],open_label=True)
                            for j in range(1,len(right)-1))):continue
            trial=g.w.fork();gg=type(g)(trial)
            prior_joint=getattr(trial,'joint_binding',False)
            if shared:trial.joint_binding=True
            def decode_trial(tokens,owner):
                return compose(gg,tokens,text,depth=depth+1,anchor=owner) or (gg.anchored(owner,tokens,text) if owner is not None else gg.clause(tokens,text))
            try:
                left=words[:i-1] if words[i-1]==',' else words[:i]
                if low[i]=='or' and not shared and getattr(trial,'active_reading',False):
                    from .grounding import construct_scoped_operand
                    a,ao=construct_scoped_operand(trial,left,decode_trial,anchor,'alternative_left')
                    b,bo=construct_scoped_operand(trial,right,decode_trial,None,'alternative_right')
                    def clause_owned(node):
                        for _ in range(16):
                            if isinstance(node,Form) and node.op in {'exists','past','perfect'}:node=node.args[0]
                            elif isinstance(node,Atom) and node.predicate=='qualified':node=dict(node.roles)['content']
                            else:break
                        return not (isinstance(node,Atom) and node.predicate=='unresolved_fragment'
                                    and dict(node.roles).get('relation')!=Ref('property_transition','relation'))
                    def explicit_clause(tokens):
                        return any(tokens[k].lower() in finite and gg.nominal_boundary(tokens[:k],open_label=True)
                                   for k in range(1,len(tokens)))
                    # Scoped recovery preserves a known clause boundary; it
                    # cannot manufacture one out of a failed nominal parse.
                    # Leave nominal alternatives to their existing constructor.
                    if (not clause_owned(a) and not explicit_clause(left) or
                            not clause_owned(b) and not explicit_clause(right)):continue
                    result=Form('or',(qualified(a,ao),qualified(b,bo))),False
                    g.w.__dict__.update(trial.__dict__)
                    return result
                # A delimited independent conjunct is a semantic operand,
                # not a requirement that its sibling decode successfully.
                # Use the same transactional boundary on either side.
                delimited=(low[i]=='and' and words[i-1]==',' and not shared and anchor is None)
                independent=delimited and independent_child(right)
                explicit_definite=(delimited and getattr(trial,'active_reading',False)
                                   and independent_child(right,allow_definite=True))
                reference_start=len(trial.active_decisions.get(trial.input_id,())) if getattr(trial,'active_reading',False) else 0
                a,ao=(scoped_child(gg,decode_trial,left,None,'coordinated_clause')
                      if independent or explicit_definite else decode_trial(left,anchor))
                reference_middle=len(trial.active_decisions.get(trial.input_id,())) if getattr(trial,'active_reading',False) else 0
                if explicit_definite:
                    # An open predicate with retained participants leaves a
                    # usable reference context. An opaque fragment can hide a
                    # nearer antecedent; it must not license a stale definite.
                    from .grounding import atoms
                    independent=independent or not any(n.predicate=='unresolved_fragment' for n in atoms(a))
                owner=subject(a) if shared else None
                if shared and (owner is None or scope_root(a)):
                    from .narrative import positive_controller
                    owner=positive_controller(a)
                    if owner is None:continue
                explicit=(anchor is None and trial.chronological and len(right)>1
                          and right[0].lower() in {'i','you'} and right[1].lower() in finite)
                # The previous conjunct owns its own conceptual participants.
                # A shared controller ranks an "its" possessor, but does not
                # eliminate the other explicitly mentioned participants.
                had_candidates='native_operand_candidates' in trial.__dict__
                old_candidates=getattr(trial,'native_operand_candidates',())
                if low[i]=='and' and getattr(trial,'active_reading',False):
                    trial.native_operand_candidates=tuple(dict.fromkeys((*old_candidates,*sorted(participant_kinds(trial,a),key=repr))))
                try:
                    if low[i]=='and' and not shared and (independent or explicit or delimited and not scope_root(a)):
                        from .language import unresolved
                        from .reading import partial
                        if unresolved(a) and not independent and not explicit:
                            b,bo=partial(None,right,'dependent_coordinated_clause')
                        else:
                            b,bo=scoped_child(gg,decode_trial,right,owner,'coordinated_clause')
                    else:b,bo=decode_trial(right,owner)
                finally:
                    if had_candidates:trial.native_operand_candidates=old_candidates
                    else:trial.__dict__.pop('native_operand_candidates',None)
                if low[i]=='and' and getattr(trial,'active_reading',False) and any(
                        d.get('kind')=='possessive_reference' and len(d.get('alternatives',()))>1
                        for d in trial.active_decisions.get(trial.input_id,())[reference_middle:]):
                    # Preserve the independent first conjunct; the second
                    # remains a candidate description with unresolved ownership.
                    b=atom('unresolved_fragment',surface=' '.join(right),reason='reference_alternatives_open',content=b)
                    bo=False
                if low[i]=='or':
                    # Disjunction preserves propositions, never asserts either.
                    # Newly introduced witnesses would otherwise escape scope.
                    if set(trial.entities)!=set(g.w.entities):raise Gap('disjunctive_witness_unresolved')
                    if scope_root(a) or scope_root(b):raise Gap('disjunctive_scope_unresolved')
                    a=Form('past',(a,)) if ao else a;b=Form('past',(b,)) if bo else b
                    result=Form('or',(a,b)),False
                else:
                    from .reading import conjunction
                    result=conjunction((a,ao),(b,bo))
                    if getattr(trial,'active_reading',False) and not ao and not bo:
                        from .situations import own_coordinated_references
                        own_coordinated_references(trial,result[0],reference_start,reference_middle,shared)
                if shared and not prior_joint:
                    from .grounding import resolve
                    result=(resolve(trial,result[0],occurrence=result[1]),result[1])
                    trial.holes.clear();trial.__dict__.pop('joint_binding',None)
                    trial.remember_discourse(result[0])
                g.w.__dict__.update(trial.__dict__)
                return result
            except Gap as exc:
                if str(exc) in {'ambiguous_reference','binding_budget','incompatible_bindings','composition_depth','token_budget'} or exc.detail.get('resolution_status') in {'ambiguous','exhausted'}:raise
                continue
    # Source clauses and query clauses construct the same controlled native
    # operand. Query inversion only places the missing typed role; it does not
    # replace purpose with a surface-string condition.
    # A prepositional 'to' with an entity remains owned by the original frame.
    if len(words)>3:
        for i in range(2,len(words)-1):
            op=low[i]; following=low[i+1]
            # A postposed instrumental participle shares the matrix controller.
            # Test the complete left operand first; do not turn a noun's
            # reduced relative into an instrumental action by token matching.
            if not query and (op=='using' and low[i-1]!='by' or op=='by' and following=='using') and not g.w.chronological and not any(w in {'which','who','that'} for w in low[:i]):
                try:
                    left=words[:i-1] if words[i-1]==',' else words[:i]
                    method=[seed['gerunds']['using']]+words[i+(2 if op=='by' else 1):]
                    candidate,trial=instrumental_method(g,left,method,text,depth,anchor)
                except Gap:continue
                # Without the explicit 'by' marker, a following participle
                # may instead restrict a nominal argument. Compare complete
                # readings transactionally; a plausible nested restriction is
                # not evidence that the matrix controller performs the method.
                if op=='using':
                    from .language import unresolved
                    other=g.w.fork();og=type(g)(other)
                    try:
                        n,o=og.anchored(anchor,words,text) if anchor is not None else og.clause(words,text)
                    except Gap as exc:
                        if exc.detail.get('resolution_status') in {'ambiguous','exhausted'}:raise
                    else:
                        if not unresolved(n) and semantic_key(n)!=semantic_key(candidate):
                            # Both descriptions were actually constructed.
                            # An owned scope can keep their native choice;
                            # ambiguity does not require discarding its known
                            # operands or exporting either trial's commitments.
                            from .reasoning import free_vars
                            stable=('entities','claims','history','events','active_decisions','seed','holes')
                            if (getattr(g.w,'active_reading',False) and not o
                                    and not free_vars(candidate) and not free_vars(n)
                                    and all(getattr(branch,key)==getattr(g.w,key)
                                            for branch in (trial,other) for key in stable)):
                                g.w.interpretation_refs=list(dict.fromkeys((
                                    *g.w.interpretation_refs,*trial.interpretation_refs,*other.interpretation_refs)))
                                return atom('unresolved_fragment',reason='native_choice',
                                            surface=' '.join(words),content=candidate,alternative=n),False
                            raise Gap('instrumental_attachment_ambiguous',{'resolution_status':'ambiguous','alternatives':[{'meaning':encode_meaning(candidate),'occurrence':False},{'meaning':encode_meaning(n),'occurrence':o}]})
                g.w.__dict__.update(trial.__dict__)
                return candidate,False
            # The original modal/intent operator owns its infinitival complement.
            if op=='to':
                prefix=[w for w in low[:i+1] if w!='not']
                phrases=[p.split() for p in seed.get('modal_phrases',{'is able to':'capable','is allowed to':'permitted','is required to':'obligatory'})]
                if prefix[-2] in set(seed['intent_forms'])|{'used'} or any(prefix[-len(p):]==p for p in phrases):continue
                if any(prefix[j] in seed.get('resource_need_forms',()) and prefix[j+1] in {'a','an'} and 'to' not in prefix[j+2:-1] for j in range(len(prefix)-3)):continue
                # A declared controller owns its first complement boundary.
                # Claiming it as purpose would discard an already grounded
                # causal/other higher-order relationship.
                owned=False
                for spec in seed.get('complement_operators',{}).values():
                    if spec.get('content')!='controlled_clause' or op not in spec.get('marker',()):continue
                    for j in range(i-1):
                        if low[j] in spec['forms'] and not any(w in spec['marker'] for w in low[j+1:i]):owned=True
                if owned:continue
            if not (op=='by' and following in seed.get('gerunds',{}) or op=='to' and controlled_predicate_start(g,following)):continue
            a,ao=child(words[:i]);s=controlled_subject(a) if op=='to' else subject(a)
            if s is None or op=='by' and scope_root(a):raise Gap('embedded_scope_unresolved')
            tail=words[i+1:];tail=[seed.get('gerunds',{}).get(following,following)]+tail[1:]
            scoped=a;binders=False
            while isinstance(scoped,Form) and scoped.op in PURPOSE_SCOPES:
                binders|=scoped.op=='exists';scoped=scoped.args[0]
            if binders and any(w.lower() in {'it','them','its','their'} for w in tail):
                raise Gap('scoped_purpose_reference_unresolved')
            def decode_purpose(tokens,owner):
                b=g.pred(owner,tokens,text,query=query,scoped=op=='to')
                from .grounding import resolve
                b=resolve(g.w,b,occurrence=ao and op=='by');g.w.holes.clear()
                return b,False
            b,_=scoped_child(g,decode_purpose,tail,s,'purpose' if op=='to' else 'method',no_witness=op=='to')
            if op=='to':return purpose_content(a,b,ao),False
            return Form('means',(qualified(a,ao),qualified(b,ao))),False
    # Dates and recurring periods are adjuncts, never place names.
    for i in range(1,len(words)-1):
        if low[i] not in {'in','on'}:continue
        t=temporal_term(words[i+1:],seed)
        if t is not None:
            a,ao=child(words[:i-1] if words[i-1]==',' else words[:i]);return qualified(a,ao,time=t),False
    if low and low[0] in {'in','on'} and ',' in words:
        i=words.index(',');t=temporal_term(words[1:i],seed)
        if t is not None:
            a,ao=child(words[i+1:]);return qualified(a,ao,time=t),False
    if not query:
        description=nominal_function(g,words,text,child)
        if description is not None:return description
    return None


def question_completions(g,options,question):
    """Supply only declared omitted roles to a native question adapter.

    All missing roles keep distinct typed placeholders. This shared path
    applies inside a modal as well as an ordinary situation selection.
    """
    expanded=[]
    for option in options:
        expanded.append((option,question))
        if question in {'who','what'} and option[-1:]==[ANSWER]:
            # A missing argument can precede an owned controlled complement.
            # Try the declared frame's last operand at that boundary and let
            # the ordinary native constructor validate both role and scope.
            for boundary in range(2,len(option)-2):
                if (option[boundary].lower()=='to'
                        and controlled_predicate_start(g,option[boundary+1])):
                    candidate=option[:boundary]+[ANSWER]+option[boundary:-1]
                    expanded.append((candidate,question))
        for i,word in enumerate(option):
            phrase=next((value for key,value in g.w.seed.get('predicate_phrases',{}).items()
                         if [token.lower() for token in option[i:]]==key.split()),None)
            frame=g.w.forms.get(phrase or word.lower())
            if not frame:continue
            spec=g.w.seed['frames'][frame];pattern=spec['pattern']
            if question=='where':
                # A declared facet can address an optional role (recipient,
                # route, etc.) rather than the last mandatory participant.
                for role in spec.get('selection_facets',{}).get('place',()):
                    adjunct=spec.get('adjuncts',{}).get(role,{})
                    markers=adjunct.get('markers',())
                    if markers and not any(str(token).lower() in markers for token in option[i+1:]):
                        expanded.append((option+[markers[0],ANSWER],'what'))
            if not pattern or not isinstance(pattern[-1],str):continue
            role=pattern[-1];expected=spec['roles'][role]
            if question=='where' and expected!='place':continue
            slot=ANSWER if question=='where' else '\0@missing:'+role
            for suffix in ([slot],[pattern[-2][0],slot] if len(pattern)>1 and isinstance(pattern[-2],list) else [slot]):
                if len(option)+len(suffix)<=80:expanded.append((option+suffix,'what' if question=='where' else question))
            suffix=[];position=len(pattern)-1
            for count in range(3):
                if position<0 or not isinstance(pattern[position],str):break
                omitted=pattern[position]
                if omitted not in spec['roles']:break
                variable=ANSWER if question=='where' and count==0 else '\0@missing:'+omitted
                part=[variable];position-=1
                if position>=0 and isinstance(pattern[position],list):
                    if not pattern[position]:break
                    part=[pattern[position][0]]+part;position-=1
                suffix=part+suffix
                if len(option)+len(suffix)<=80:expanded.append((option+suffix,'what' if question=='where' else question))
    return expanded


def completed_query(world,node):
    """Preserve the past scope supplied by question inversion.

    A past stative predicate describes an earlier condition; it does not
    execute an event or inspect today's state. The same helper serves leading
    auxiliary and WH inversion. Existing temporal scopes remain intact while
    each unscoped predicate sibling receives the question's past qualifier.
    """
    if isinstance(node,Form):
        if node.op in LINKS and len(node.args)==2:
            def earlier(value):
                if isinstance(value,Atom) and value.predicate=='qualified':
                    fields=dict(value.roles);body=fields.get('content')
                    spec=world.seed['frames'].get(body.predicate,{}) if isinstance(body,Atom) else {}
                    if spec and not spec.get('stative'):
                        fields['occurrence']=True
                    else:fields['content']=completed_query(world,body)
                    return atom('qualified',**fields)
                return completed_query(world,value)
            first,last=node.args
            if node.op=='purpose' and isinstance(first,Atom) and first.predicate=='qualified':
                matrix=dict(first.roles).get('content')
                spec=world.seed['frames'].get(matrix.predicate,{}) if isinstance(matrix,Atom) else {}
                if not spec or spec.get('stative'):
                    if isinstance(last,Atom) and last.predicate=='qualified':
                        return purpose_content(completed_query(world,matrix),dict(last.roles)['content'])
            return Form(node.op,(earlier(first),earlier(last) if node.op=='means' else last),node.var,node.domain)
        if node.op=='not':
            return Form('not',(completed_query(world,node.args[0]),))
        if node.op in {'and','or'}:
            return Form(node.op,tuple(completed_query(world,arg) for arg in node.args),
                        node.var,node.domain)
        if node.op in {'exists','forall'}:
            return Form(node.op,(completed_query(world,node.args[0]),),node.var,node.domain)
    if isinstance(node,Atom) and node.predicate=='qualified':
        roles=dict(node.roles)
        if 'content' in roles:
            roles['content']=completed_query(world,roles['content'])
            return atom('qualified',**roles)
    # Built-in native relations and declared relation contracts are temporal
    # meanings too; restricting inversion to frames silently made HAD current.
    temporal_predicates=(set(world.seed['frames'])|set(world.seed.get('relations',{}))
                         |{'has','in','isa','state','count','count_bound','unresolved_property'})
    return (Form('past',(node,))
            if isinstance(node,Atom) and node.predicate in temporal_predicates else node)


def guarded_wh(g,words,text,cut,depth=0):
    """Decode a WH matrix and its condition as separate native operands.

    The goal stays under the exact condition through the existing
    ``described_part`` context contract. The condition is an assumption: no
    witness, occurrence or bare fact is exported from it. Definite guard
    participants are binder/domain descriptions, matching the declarative
    conditional path.
    """
    matrix_words=words[:cut]
    condition_words=words[cut+1:]
    while condition_words and str(condition_words[0])==',':
        condition_words=condition_words[1:]
    if len(matrix_words)<3 or not condition_words:return None
    trial=g.w.fork();gg=type(g)(trial)
    binders=definite_guard_binders(gg,condition_words,text,depth)
    fields=('conditional_participants','_conditional_participant_domains',
            '_conditional_participant_scope')
    prior={key:(key in trial.__dict__,trial.__dict__.get(key)) for key in fields}
    if binders:
        trial.conditional_participants=tuple(v for v,_ in binders)
        trial._conditional_participant_domains={v:d for v,d in binders}
    def decode_condition(tokens,owner):
        return (compose(gg,tokens,text,depth=depth+1,anchor=owner)
                or gg.clause(tokens,text,False))
    try:
        condition,co=scoped_child(gg,decode_condition,condition_words,None,
                                  'condition',no_witness=True)
    except Gap as exc:
        trial=g.w.fork();gg=type(g)(trial)
        from .reading import open_attachment
        condition=open_attachment(None,condition_words,'condition:'+str(exc))
        co=False
    finally:
        for key,(present,value) in prior.items():
            if present:trial.__dict__[key]=value
            else:trial.__dict__.pop(key,None)
    if co:condition=Form('past',(condition,))
    for variable,domain in reversed(binders):
        condition=Form('forall',(condition,),variable,domain)
    try:result=wh(gg,matrix_words,text)
    except Gap as exc:
        from .grounding import blocking_gap
        if blocking_gap(exc):raise
        return None
    # ``wh`` legitimately returns None when no WH contract applies. That is an
    # open/unmapped question, not a crash and not a Gap.
    if result is None:return None
    goal,occurrence=result
    if occurrence:goal=qualified(goal,True)
    g.w.__dict__.update(trial.__dict__)
    return atom('described_part',content=goal,context=condition),False


def wh(g,words,text):
    low=[w.lower() for w in words];q=low[0]
    quantity=qualitative_existence(g,words,text,query=True)
    if quantity is not None:return quantity
    if q not in {'who','what','when','why','how','where'} or len(words)<3:return None
    # A WH matrix followed by its condition is decoded in two owned operands
    # before any modal-WH candidate search can consume the whole question.
    from .decoding_trace import quotation_regions
    regions=quotation_regions(words)
    if regions is not None:
        level=0
        for index,token in enumerate(words):
            surface=token.lower()
            if surface=='(':level+=1
            elif surface==')':level-=1
            elif (level==0 and surface=='if' and index>1
                  and words[index-1].lower()!='as'
                  and not any(start<index<end for start,end in regions)):
                guarded=guarded_wh(g,words,text,index)
                if guarded is not None:return guarded
                break
    if q=='what' and low[1:3]==['happens','as'] and not g.w.chronological:
        trial=g.w.fork();gg=type(g)(trial);trial.descriptive_scope=True
        condition,occ=compose(gg,words[3:],text,query=True) or gg.clause(words[3:],text,True)
        if occ or set(trial.entities)!=set(g.w.entities):raise Gap('generic_temporal_question_scope')
        g.w.interpretation_refs.extend(trial.interpretation_refs)
        return Form('generic',(Form('while',(qualified(Var('answer','meaning')),qualified(condition))),)),False
    if q=='what' and low[1] in {'is','are'}:
        for phrase,spec in g.w.seed.get('compositional_questions',{}).items():
            suffix=phrase.split()
            if len(words)<=len(suffix)+2 or low[-len(suffix):]!=suffix:continue
            body=words[2:-len(suffix)];label=' '.join(w.lower() for w in body)
            owner=g.np(body,text,query=True,concept=True,as_kind=not g.w.chronological and not g.w.candidates(label),allow_new=False)
            frame=g.w.seed['frames'].get(spec['relation'],{})
            sort='any' if spec['answer_role'] in frame.get('concept_roles',()) else 'entity'
            return atom(spec['relation'],**{spec['subject_role']:owner,spec['answer_role']:Var('answer',sort)}),False
    location=described_location(g,words,text)
    if location is not None:return location
    if q=='why' and low[1] in {'do','does'} and 'during' in low[3:] and not g.w.chronological:
        i=low.index('during',3)
        process=g.np(words[i+1:],text,query=True,as_kind=True)
        effect,occ=g.clause(words[2:i],text,True)
        if occ:raise Gap('definition_question_aspect')
        context=Form('because',(qualified(effect),qualified(Var('answer','meaning'))))
        return atom('definition_part',subject=process,content=effect,context=context),False
    for i in range(3,len(words)-1):
        if low[i] not in {'in','on'}:continue
        t=temporal_term(words[i+1:],g.w.seed)
        if t is None:continue
        base=wh(g,words[:i],text)
        if base is not None:
            return Form('and',(base[0],atom('qualifier',id=Var('@situation','any'),kind='time',value=t))),False
    if q in {'who','what'} and low[1] in {'do','does'} and 'during' in low[3:] and not g.w.chronological:
        i=low.index('during',3)
        process=g.np(words[i+1:],text,query=True,as_kind=True)
        base=wh(g,words[:i],text)
        if base and isinstance(base[0],Atom) and base[0].predicate=='situation':
            return atom('definition_part',subject=process,content=dict(base[0].roles)['content'],context=Var('@context','meaning')),False
    if q=='what' and low[1:3]==['happens','during'] and not g.w.chronological:
        process=g.np(words[3:],text,query=True,as_kind=True)
        return atom('definition',subject=process,kind=Var('@category','kind'),content=Var('answer','meaning')),False
    if q=='what' and low[1] in {'causes','cause'} and not g.w.chronological:
        k=g.np(words[2:],text,query=True,as_kind=True)
        return selection(atom('happen',subject=k),'why',mode='generic',relation='causal_type'),False
    if q=='how' and low[1] in {'many','much','long','old'}:
        if low[1]=='much':
            from .concepts import active_symbolic_question
            return active_symbolic_question(g,words,text)
        return None
    if q=='what' and low[1] in g.w.seed['modal_forms'] and low[-3:]==['be','used','for']:
        s=g.np(words[2:-3],text,query=True)
        content=atom('function',subject=s,content=Var('answer','meaning'))
        sense=g.w.seed.get('functional_modal_senses',{}).get('function',{}).get(low[1],g.w.seed['modal_forms'][low[1]])
        if sense=='modal_unspecified':return atom('modal_unspecified',form=low[1],content=content),False
        return Form(sense,(content,)),False
    if q=='what' and low[1]=='should' and len(words)>=4 and low[-1]=='do':
        # Normative selection asks which already retained goal applies. It is
        # not a desire fact, a permission, an authorization or an execution.
        # Limitation: goals carry no temporal/status slot here, so a retained
        # past desire can still answer 'what should I do'; only an explicit
        # goal-time contract could filter it, and none exists yet.
        trial=g.w.fork()
        owner=type(g)(trial).np(words[2:-1],text,query=True,allow_new=False)
        # Merge only a successful owner decode: a failed reference must not
        # leave its discourse mentions in the question world.
        g.w.__dict__.update(trial.__dict__)
        receipt='query_interpretation:'+json.dumps(
            {'kind':'normative_goal_selection','selection':'existing_goal',
             'owner':encode_meaning(owner)},sort_keys=True)
        if receipt not in g.w.interpretation_refs:g.w.interpretation_refs.append(receipt)
        return atom('goal',owner=owner,content=Var('answer','meaning')),False
    if q in {'who','what'} and low[1] in g.w.seed['modal_forms']:
        # The missing participant stays inside the original modal meaning.
        # Native modal resolution decides the sense; no performed act follows.
        base=words[2:];finite=set(g.w.forms)|{'is','are','be','has','have','not'}
        options=[]
        if base and base[0].lower() in finite:options.append([ANSWER,words[1]]+base)
        for i in range(1,len(base)):
            if base[i].lower() in finite:options.append(base[:i]+[words[1]]+base[i:]+[ANSWER])
        candidates=[];exact=[]
        from .reasoning import free_vars
        for option,_ in question_completions(g,options,q):
            trial=g.w.fork()
            try:
                gg=type(g)(trial)
                node,occ=compose(gg,option,text,True) or gg.clause(option,text,True)
                if not occ and any(v.name=='answer' for v in free_vars(node)):
                    from .reading import modal_content_question
                    selected=modal_content_question(trial,node)
                    candidates.append((selected if selected is not None else node,trial))
                    if option in options:exact.append(candidates[-1])
            except Gap:pass
        if exact:candidates=exact
        if len({semantic_key(n) for n,_ in candidates})!=1:raise Gap('modal_wh_meaning_unresolved')
        node,trial=candidates[0];g.w.interpretation_refs.extend(trial.interpretation_refs)
        return node,False
    if q=='why' and low[1] in {'is','are'} and low[-1]=='used':
        s=g.np(words[2:-1],text,query=True)
        content=Form('purpose',(qualified(Var('@action','meaning')),qualified(Var('answer','meaning'))))
        return atom('function',subject=s,content=content),False
    if q=='what' and low[1:3]==['action','is'] and low[-2:]==['used','for']:
        s=g.np(words[3:-2],text,query=True)
        return atom('function_action',subject=s,action=Var('answer','action')),False
    if q=='what' and low[1] in {'is','are'} and low[-2:]==['used','for']:
        s=g.np(words[2:-2],text,query=True)
        return atom('function',subject=s,content=Var('answer','meaning')),False
    if q=='what' and low[1] in {'is','are','was','were'} and low[-2:]==['often','called']:
        s=g.np(words[2:-2],text,query=True)
        return atom('designation',subject=s,label=Var('answer','text'),frequency='often'),False
    if q=='what' and low[1] in {'is','are','was','were'}:return None
    if q=='where' and low[1] in {'is','are','was','were'}:return None
    aux=low[1];past=aux=='did';options=[]
    # ``how`` and ``where`` are the same modal facet adapter: the modal owns
    # the decoded action and the facet supplies its own selection contract
    # (method link or place qualifier). One option limit and one work
    # allowance are shared by every modal facet candidate.
    modal_facet=q in {'how','where'} and aux in g.w.seed['modal_forms']
    modal_truncated=False
    if aux in {'did','do','does'} or modal_facet:
        base=words[2:]
        if q in {'who','what'}:
            # The missing argument occupies a typed role in the same frame.
            if base and base[0].lower() in g.w.forms:options.append([ANSWER]+base)
            if base:options.append(base+[ANSWER])
        elif modal_facet:
            # The modal stays after the explicit subject and owns the decoded
            # action. modal_unspecified(form, content) is preserved in the
            # selected content; this adapter supplies no method, participant
            # or occurrence of its own.
            finite=set(g.w.forms)|{'is','are','be','has','have','not'}|set(g.w.seed['modal_forms'])
            raw=[]
            # Prefer the first finite verb after a complete subject; a
            # sentence-initial finite is only a fallback.
            for i in range(1,len(base)):
                if base[i].lower() in finite:raw.append(base[:i]+[words[1]]+base[i:])
            if base and base[0].lower() in finite:raw.append([words[1]]+base)
            for option in raw:
                if option not in options:options.append(option)
            modal_truncated=len(options)>HOW_MODAL_OPTION_LIMIT
            options=options[:HOW_MODAL_OPTION_LIMIT]
            if not options:raise Gap(('how' if q=='how' else 'where')+'_modal_unresolved')
        else:options.append(base)
    elif aux in {'is','are','am','was','were'} and q in {'why','how','when','where'}:
        for i in range(1,len(words)-2):options.append(words[2:2+i]+[words[1]]+words[2+i:])
    elif q in {'who','what'}:
        options.append([ANSWER]+words[1:]);past=aux in g.w.seed['completed_forms']
    else:return None
    # Supply missing frame arguments as typed query variables, not invented facts.
    # At most three trailing roles may be omitted. Each has its own variable;
    # source/destination omissions must never force those roles to be equal.
    # A modal facet question already owns its answer variable through the
    # selection below, so it must not be expanded into frame completions.
    expanded=([(option,q) for option in options] if modal_facet
              else question_completions(g,options,q))
    def modal_senses(form):
        senses=set(g.w.seed.get('modal_senses',{}).get(form,()))
        for table in ('functional_modal_senses','declarative_modal_senses'):
            for spec in g.w.seed.get(table,{}).values():
                value=spec.get(form) if isinstance(spec,dict) else None
                if isinstance(value,str):senses.add(value)
                elif isinstance(value,(list,tuple)):senses.update(value)
        return senses
    def modal_survives(node,form):
        """The inserted modal stays the operator of the selected action.

        Modals inside nominal restrictions (a relative clause, an open
        nominal or a participant description) do not license the question:
        they modify the restricted operand, not the main predicate. The one
        surviving modal must also wrap every exposed action.
        """
        restrictions={'restricted','participant_description',
                      'unresolved_fragment','unresolved_nominal'}
        senses=modal_senses(form)
        modals=[];exposed=[]
        def walk(value,restricted=False,modal_owner=False):
            if isinstance(value,Atom):
                if value.predicate in restrictions:
                    for _,child in value.roles:walk(child,True,modal_owner)
                    return
                is_modal=(value.predicate in {'modal_unspecified','modal'}
                          and dict(value.roles).get('form')==form)
                if is_modal and not restricted:modals.append(value)
                is_action=(value.predicate in g.w.seed['frames']
                           and value.predicate not in {'modal_unspecified','modal'})
                if is_action and not restricted and not modal_owner:
                    exposed.append(value)
                for _,child in value.roles:
                    walk(child,restricted,modal_owner or is_modal)
            elif isinstance(value,Form):
                is_modal=value.op in senses
                if is_modal and not restricted:modals.append(value)
                for arg in value.args:
                    walk(arg,restricted,modal_owner or is_modal)
                if value.domain is not None:
                    walk(value.domain,restricted,modal_owner)
        walk(node)
        return len(modals)==1 and not exposed
    successes=[];exact=[];role_completions=[];ambiguous=[]
    for opt,facet in expanded:
        trial=g.w.fork();trial.past_query=past;gg=type(g)(trial)
        try:
            n,occ=compose(gg,opt,text,True) or gg.clause(opt,text,True)
            if past:n=completed_query(trial,n)
            if modal_facet and not modal_survives(n,aux):continue
            from .reasoning import free_vars
            if facet in {'who','what'} and not any(v.name=='answer' for v in free_vars(n)):continue
            if q in {'who','what'} and (past or occ):mode='occurrence'
            else:mode='occurrence' if past or occ else 'assertion' if q in {'why','how'} and aux in {'is','are','am','was','were'} else None
            if isinstance(n,Atom) and n.predicate=='happen' and isinstance(dict(n.roles).get('subject'),Ref) and dict(n.roles)['subject'].sort=='kind':mode='generic'
            signed=n.args[0] if isinstance(n,Form) and n.op=='not' else n
            owner=subject(signed)
            current=facet in {'why','how'} and aux in {'is','are','am'} and isinstance(owner,Ref) and owner.sort!='kind'
            # selection() gives the method its own @related situation
            # variable, separate from the @situation being asked about. The
            # adapter relies on source method links having distinct endpoints
            # (no self-method); it neither asserts nor proves that inequality.
            # Native links already own their endpoint constraints. Wrapping a
            # purpose-filtered role query as one situation would look for a
            # fictitious situation whose content is the whole relation.
            native_role=(facet in {'who','what'} and
                         (past or q=='where' or isinstance(n,Form) and n.op in LINKS))
            candidate=n if native_role else selection(n,facet,mode=mode,current=current)
            successes.append((candidate,trial))
            if opt in options:exact.append((candidate,trial))
            elif q=='where' and facet=='what':
                # An explicit native place-role declaration owns this gap.
                # Prefer that participant query over a free situation-place
                # qualifier that ignores the verb's lexical role structure.
                role_completions.append((candidate,trial))
        except Gap as exc:
            if modal_facet:
                # A clause cut may be ambiguous only because one alternative
                # kept the inserted modal and another dropped it. When the
                # decoder reports equivalent commitments and exactly one
                # alternative still carries that modal, select it.
                alternatives=exc.detail.get('alternatives') or []
                meanings=[]
                for row in alternatives:
                    if not isinstance(row,dict):continue
                    try:value=decode(row.get('meaning'))
                    except (ValueError,TypeError,KeyError):continue
                    if modal_survives(value,aux):
                        meanings.append((value,bool(row.get('occurrence'))))
                keys={semantic_key(value) for value,_ in meanings}
                if exc.detail.get('commitments_equivalent') and len(keys)==1:
                    value,occurrence=meanings[0]
                    if q in {'who','what'} and (past or occurrence):mode='occurrence'
                    else:mode='occurrence' if past or occurrence else 'assertion' if q in {'why','how'} and aux in {'is','are','am','was','were'} else None
                    trial=g.w.fork()
                    candidate=selection(value,q,mode=mode)
                    successes.append((candidate,trial));exact.append((candidate,trial))
                    continue
            from .grounding import blocking_gap
            if blocking_gap(exc):ambiguous.append(exc)
            continue
    if role_completions:successes=role_completions
    elif exact:successes=exact
    if not successes and ambiguous:raise ambiguous[0]
    if modal_facet and not successes:
        if modal_truncated:raise Gap('question_work_budget')
    if not successes:
        from .concepts import active_symbolic_question
        symbolic=active_symbolic_question(g,words,text)
        if symbolic is not None:return symbolic
        raise Gap('wh_meaning_unresolved')
    if len({semantic_key(n) for n,_ in successes})!=1:raise Gap('wh_meaning_ambiguous')
    if modal_facet and modal_truncated:
        # The selected meaning came from the retained prefix of the bounded
        # option search; say so instead of presenting it as exhaustive.
        marker='query_modal_search:truncated'
        if marker not in g.w.interpretation_refs:g.w.interpretation_refs.append(marker)
    n,trial=successes[0];g.w.interpretation_refs.extend(trial.interpretation_refs)
    return n,False
