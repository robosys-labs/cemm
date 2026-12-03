"""Bounded surface adapter for recursive situation modifiers and WH slots.
All children use the same Grounder and all answers are native graph joins.
"""
from copy import deepcopy
from datetime import date
import re
from .model import Atom,Form,Ref,Var,Number,atom,encode as encode_meaning
from .world import Gap
from .situations import LINKS,qualified,selection
from .reasoning import semantic_key
from .decoding_trace import traced

ANSWER='\0answer'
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

def controlled_subject(node):
    """Read the controller through one owned scope without asserting its body."""
    if isinstance(node,Form) and node.op in PURPOSE_SCOPES|{'ongoing','perfect'}:return controlled_subject(node.args[0])
    if isinstance(node,Atom) and node.predicate in {'qualified','modal_unspecified'}:return controlled_subject(dict(node.roles)['content'])
    if isinstance(node,Atom) and node.predicate=='goal':return dict(node.roles).get('owner')
    return subject(node)


def shared_controller(node):
    """A conjunct can reuse a controller without moving an operand binder.

    An existential patient belongs to its clause. It does not put an
    independently named subject under hypothetical scope. Conversely a
    quantified subject, modal, negation or report cannot license an omitted
    controller in a sibling. Keep the original tree and its binders intact.
    """
    if isinstance(node,Form) and node.op in {'exists','past'} and len(node.args)==1:
        owner=shared_controller(node.args[0])
        if node.op=='exists':
            from .reasoning import free_vars
            if owner is None or node.var in free_vars(owner):return None
        return owner
    if isinstance(node,Atom) and node.predicate=='qualified':
        roles=dict(node.roles)
        if set(roles)=={'content','occurrence'}:return shared_controller(roles['content'])
        return None
    if scope_root(node):return None
    return subject(node)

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

def topical_description(g,words,text):
    """An explicit contextual selector is a ranked topic, not class identity."""
    low=[w.lower() for w in words]
    if not low or low[0]!='in' or ',' not in words:return None
    boundary=words.index(',');body=words[boundary+1:];lows=low[boundary+1:]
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
def scoped_child(g,decode,tokens,owner,role,*,no_witness=False,recover=None):
    from .grounding import construct_operand
    return construct_operand(g.w,tokens,decode,owner,role,no_witness=no_witness,recover=recover)


def independent_child(words):
    """A missing sibling cannot license resolving an anaphor against stale
    context. Require an explicit operand and no dependent reference before
    recovering a different clause after an unresolved antecedent.
    """
    from .language import PRONOUN
    dependent=PRONOUN|{'my','your','his','her','its','our','their','this','that','these','those','former','latter','there','such','the'}
    return bool(words) and not any(w.lower() in dependent for w in words)


def coordinate_clauses(g,words,text,depth=0,anchor=None,*,boundaries=None):
    """Use the same scoped children for ordinary and owned clause boundaries."""
    low=[w.lower() for w in words];seed=g.w.seed
    if boundaries is None and 'and' in low and 'or' in low:raise Gap('coordination_scope_ambiguous')
    from .language import BE
    finite={'is','are','was','were','has','have'}|set(g.w.forms)|set(seed['modal_forms'])
    for i in range(1,len(words)-1):
        if boundaries is not None and i not in boundaries:continue
        if low[i] not in {'and','or'}:continue
        right=words[i+1:]
        from .meaning_graph import narrative_prefix
        prefix=narrative_prefix(g.w,right) if not g.w.chronological else ()
        predicate_right=right[len(prefix):]
        if not predicate_right:continue
        if (getattr(g.w,'continuous_partial',False) and len(predicate_right)>2
                and str(predicate_right[0]).lower().isalpha()
                and str(predicate_right[0]).lower().endswith('ly')
                and str(predicate_right[0]).lower() not in g.w.forms
                and str(predicate_right[1]).lower() in g.w.forms):
            predicate_right=predicate_right[1:]
        head=str(predicate_right[0]).lower()
        shared=head in finite
        # A possessive determiner starts an object nominal, not a new
        # pronominal controller plus an unknown verb. Keep that reading
        # with the shared operand constructor unless an explicit finite
        # predicate supplies an independent clause boundary.
        if not shared and head in {'my','your','his','her','its','our','their'}:
            nominal_right=predicate_right
            # A later shared predicate belongs to the outer coordination.
            # Its finite verb is not evidence that this possessive member
            # is itself a clause ("... and her coat, and went ...").
            for j,word in enumerate(predicate_right[1:],1):
                if str(word).lower() not in {',','and','or'}:continue
                tail=predicate_right[j:]
                while tail and str(tail[0]).lower() in {',','and','or'}:tail=tail[1:]
                if tail and str(tail[0]).lower() in finite:
                    nominal_right=predicate_right[:j]
                break
            if (not any(str(w).lower() in finite for w in nominal_right[1:])
                    and g.nominal_boundary(nominal_right,open_label=True)):
                continue
        # A property with a homographic verb sense remains in the
        # copular operand parser when it has no verbal arguments.
        # Otherwise "was blue and warm" becomes a present warming event.
        if len(predicate_right)==1 and head in seed.get('properties',{}) and any(w in BE for w in low[:i]):continue
        # A complete quantified/marked nominal remains a possible object
        # member. Its final unfamiliar noun is not an independently licensed
        # verb merely because an open clause cut can be imagined there.
        if (not shared and not any(w.lower() in finite for w in predicate_right)
                and g.nominal_boundary(predicate_right,open_label=True)):
            continue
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
            # A delimited independent conjunct is a semantic operand,
            # not a requirement that its sibling decode successfully.
            # Use the same transactional boundary on either side.
            delimited=(low[i]=='and' and words[i-1]==',' and not shared and anchor is None)
            independent=delimited and independent_child(right)
            a,ao=(scoped_child(gg,decode_trial,left,None,'coordinated_clause')
                  if independent else decode_trial(left,anchor))
            owner=shared_controller(a) if shared else None
            if shared and owner is None:continue
            explicit=(anchor is None and trial.chronological and len(right)>1
                      and right[0].lower() in {'i','you'} and right[1].lower() in finite)
            if low[i]=='and' and not shared and (independent or explicit or delimited):
                from .language import unresolved
                from .reading import partial
                if unresolved(a) and not independent and not explicit:
                    b,bo=partial(None,right,'dependent_coordinated_clause')
                else:
                    # A comma-delimited clause keeps its own scope even
                    # when the left clause is modal or conditional. Any
                    # missing definite operand stays local to the right;
                    # a scoped sibling cannot introduce its witness.
                    b,bo=scoped_child(gg,decode_trial,right,owner,'coordinated_clause',
                                      no_witness=delimited and scope_root(a) and not independent)
            elif low[i]=='and' and shared and not trial.chronological and getattr(trial,'continuous_partial',False):
                # The independently decoded controller also owns an unread
                # continuation. Keep that local hole beside the understood
                # first predicate; a later nominal failure cannot erase it.
                # A typed role conflict must still reach the native role
                # dependency constructor; a whole-child hole would erase
                # the known frame and its unresolved argument.
                def recover_shared(exc):
                    return (not str(exc).startswith('literal_kind_mismatch:')
                            and all(recover_shared(cause) for cause in getattr(exc,'causes',())))
                b,bo=scoped_child(gg,decode_trial,right,owner,'shared_predicate',recover=recover_shared)
            else:b,bo=decode_trial(right,owner)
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
    return None


def expository_examples(g,words,text):
    """Explicit example lists own their category and each local member.

    Inclusion alone does not imply taxonomy. An explicit example cue is
    required; an unread sibling remains a gap and every modal stays outside
    the entire list. No example introduces an actual scene participant.
    """
    if g.w.chronological:return None
    low=[w.lower() for w in words];category=None;tail=None;modal=None;inclusion=None;frequency=None;example_words=None
    cues=set(g.w.seed.get('classification_examples',{}))
    includes=[i for i in range(1,len(low)-2) if low[i] in {'include','includes'}]
    if len(includes)==1:
        i=includes[0];prefix=words[:i]
        if prefix and prefix[-1].lower() in {'typically','commonly'}:
            frequency=prefix[-1].lower();prefix=prefix[:-1]
        if low[i+1:i+3]==['things','like']:
            category=prefix;tail=words[i+3:];inclusion=low[i];example_words=words[i+1:]
        elif len(prefix)>2 and prefix[0].lower() in cues and prefix[1].lower()=='of':
            category=prefix[2:];tail=words[i+1:]
        # A plural category is not an arbitrary named collection. Explicit
        # 'examples of' supplies this evidence independently of agreement.
        elif low[i+1:i+3]==['examples','of']:
            return None
    if category is None:
        for i in range(2,len(words)-4):
            if (low[0] in {'a','an'} and low[i] in g.w.seed['modal_forms']
                    and low[i+1:i+4]==['be','something','like']):
                category=words[:i];tail=words[i+4:];modal=low[i];example_words=words[i+2:];break
    if not category or not tail:return None
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    reserved=BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(g.w.seed['modal_forms'])|{'not','never','every','all','no'}
    bare=category[1:] if category[0].lower() in ARTICLE else category
    if not bare or any(w.lower() in reserved for w in bare):return None
    label=g.kind(category,allow_label=True)
    if not inclusion and (g.w.candidates(label) or g.w.candidates(' '.join(w.lower() for w in bare))):return None
    target=Ref(label,'kind');chunks=[];start=0;level=0;joins=set()
    if example_words is not None:
        # Use the same recursive example operand as ordinary nouns and
        # questions. Enumerated alternatives are offered illustrations,
        # not proposition-level disjunctions or category assertions. A
        # partly read member stays local to its own native description.
        trial=g.w.fork();gg=type(g)(trial)
        descriptor=gg.np(example_words,text,concept=True,as_kind=True,allow_new=False,allow_label=True)
        if not isinstance(descriptor,Atom) or descriptor.predicate!='illustrated':raise Gap('example_operand_unresolved')
        if inclusion:
            body=atom('unresolved_action',surface=inclusion,subject=target,object=descriptor,
                      **({'frequency':Ref(frequency,'frequency')} if frequency else {}))
        else:
            body=atom('illustrated',subject=target,examples=dict(descriptor.roles)['examples'])
            sense=g.w.seed['modal_forms'][modal]
            body=atom('modal_unspecified',form=modal,content=body) if sense=='modal_unspecified' else Form(sense,(body,))
        g.w.__dict__.update(trial.__dict__);g.w.focus=target
        return body,False
    for i,word in enumerate(tail):
        if word=='(':level+=1
        elif word==')':level-=1
        if level==0 and word.lower() in {',','and','or'}:
            if word.lower()!=',':joins.add(word.lower())
            if i>start:chunks.append(tail[start:i])
            elif word.lower() not in {'and','or'} or i==0 or tail[i-1]!=',':raise Gap('example_member_missing')
            start=i+1
    if start<len(tail):chunks.append(tail[start:])
    if not chunks or len(chunks)>8:raise Gap('example_budget')
    from .relational import classify
    from .reading import open_attachment
    nodes=[]
    for chunk in chunks:
        try:
            candidate=chunk[1:] if chunk[0].lower() in ARTICLE else chunk
            if not candidate or any(w.lower() in reserved|{',','and','or'} for w in candidate):raise Gap('example_member_scope')
            member=Ref(g.kind(chunk,allow_label=True),'kind')
            if g.w.candidates(member.name):raise Gap('example_instance_scope')
            nodes.append(atom('illustration',subject=member) if inclusion else
                         classify(g.w,member,target,example_frequency=Ref('unspecified','frequency')))
        except Gap:
            nodes.append(open_attachment(target,chunk,'example_member_unresolved'))
    if not any(isinstance(n,Atom) and n.predicate in {'example_of','illustration'} for n in nodes):return None
    body=nodes[0] if len(nodes)==1 else Form('or' if 'or' in joins else 'and',tuple(nodes))
    if len(joins)>1:body=open_attachment(target,tail,'example_coordination_scope',content=body)
    if inclusion:
        # 'Bags include things like zippers' can describe parts, while
        # 'Obligations include things like rent' can enumerate a category.
        # The shared surface alone cannot select that relation.
        obj=atom('illustrated',subject=Ref('thing','kind'),examples=body)
        body=atom('unresolved_action',surface=inclusion,subject=target,object=obj,
                  **({'frequency':Ref(frequency,'frequency')} if frequency else {}))
    if modal:
        sense=g.w.seed['modal_forms'][modal]
        body=atom('modal_unspecified',form=modal,content=body) if sense=='modal_unspecified' else Form(sense,(body,))
    g.w.focus=target
    return body,False


def expository_clause_boundary(g,words,text,depth):
    """An independent finite sibling cannot become an opaque example member.

    Accept only a source comma-and boundary with an example-owned left side,
    a closed right clause, and no competing nominal/activity reading. Trials
    never supply discourse bindings or witnesses to the actual coordinator.
    """
    low=[w.lower() for w in words]
    if 'like' not in low and not set(low)&set(g.w.seed.get('classification_examples',{})):return None
    from .grounding import blocking_gap
    from .language import unresolved
    from .reasoning import free_vars
    for i in range(2,len(words)-2):
        if low[i]!='and' or words[i-1]!=',':continue
        right=words[i+1:]
        if not independent_child(right):continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            if expository_examples(gg,words[:i-1],text) is None:continue
        except Gap as exc:
            if blocking_gap(exc):raise
            continue
        # A valid listed nominal, including an activity or relative clause,
        # keeps its example scope even if a speculative finite parse exists.
        trial=g.w.fork();gg=type(g)(trial)
        try:gg.np(right,text,concept=True,as_kind=True,allow_new=False,allow_label=True)
        except Gap as exc:
            if blocking_gap(exc):continue
        else:continue
        trial=g.w.fork();gg=type(g)(trial)
        try:
            node,_=compose(gg,right,text,depth=depth+1) or gg.clause(right,text)
            if unresolved(node) or free_vars(node):continue
        except Gap as exc:
            if blocking_gap(exc):raise
            continue
        return i
    return None


def modified_predicate_phrase(g,owner,words,text,query=False,scoped=False):
    """Retain an intervening unknown modifier on a declared predicate phrase.

    The phrase supplies the operation; the modifier owns its entire meaning.
    This is deliberately opaque: likely, nearly and manner readings are not
    equated, and no naked proposition is licensed by retaining the child.
    """
    if g.w.chronological or len(words)<4:return None
    low=[word.lower() for word in words]
    from .language import BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    if low[0] not in BE:return None
    reserved=BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(g.w.forms)|set(g.w.seed['modal_forms'])|{'not','never','no'}
    candidates=[]
    for phrase,surface in g.w.seed.get('predicate_phrases',{}).items():
        parts=phrase.split()
        if len(parts)<2 or parts[0]!=low[0]:continue
        for end in range(2,min(len(words)-len(parts)+2,5)):
            modifiers=low[1:end]
            if (not all(word.isalpha() and word not in reserved for word in modifiers)
                    or not any(word.endswith('ly') for word in modifiers)
                    or low[end:end+len(parts)-1]!=parts[1:]):continue
            trial=g.w.fork();gg=type(g)(trial)
            previous=trial.__dict__.get('modal_operand_scope')
            trial.modal_operand_scope=True
            try:
                body=gg.pred(owner,[surface]+words[end+len(parts)-1:],text,query,True)
                if trial.entities!=g.w.entities or trial.claims!=g.w.claims or trial.events!=g.w.events:continue
            except Gap as exc:
                from .grounding import blocking_gap
                if blocking_gap(exc):raise
                continue
            finally:
                if previous is None:trial.__dict__.pop('modal_operand_scope',None)
                else:trial.modal_operand_scope=previous
            from .reading import open_attachment
            node=(atom('unresolved_fragment',subject=owner,surface=' '.join(words[1:end]),
                       reason='predicate_phrase_modifier_scope',content=body) if query else
                  open_attachment(owner,words[1:end],'predicate_phrase_modifier_scope',content=body))
            candidates.append((node,trial))
    if not candidates:return None
    if len({semantic_key(node) for node,_ in candidates})!=1:raise Gap('predicate_phrase_modifier_ambiguous')
    node,trial=candidates[0];g.w.__dict__.update(trial.__dict__)
    return node


def measured_description(g,words,text,*,anchor=None):
    """Retain an explicit quantity on its named owner and property.

    Unknown dimensions or units are source descriptions in the existing
    unresolved-property term. They never register a physical dimension,
    authorize conversion or write an actual state. Parenthetical alternate
    values remain annotations, not an asserted equality or a second state.
    """
    if g.w.chronological:return None
    low=[w.lower() for w in words]
    cuts=[i for i,w in enumerate(low) if w in {'is','are','was','were'} or anchor is not None and w=='be']
    if len(cuts)!=1:return None
    i=cuts[0]
    if anchor is None and not i or anchor is not None and i:return None
    before=words[:i];tail=words[i+1:];lows=low[i+1:]
    if not tail:return None
    negative=lows[0]=='not'
    if negative:tail=tail[1:];lows=lows[1:]
    property_words=None;owner_words=before
    if len(lows)>=4 and lows[-2]=='in':
        property_words=tail[-1:];tail=tail[:-2]
    elif before:
        bare=before[1:] if before[0].lower()=='the' else before
        names=[w.lower() for w in bare]
        if 'of' not in names:return None
        j=names.index('of');property_words=bare[:j];owner_words=bare[j+1:]
    if not property_words or anchor is None and not owner_words:return None
    from .reading import explicit_quantity
    measurement=explicit_quantity(g,tail)
    if measurement is None:return None
    value,annotation=measurement
    dimension=g.kind(property_words,allow_label=True)
    modifiers=[]
    if anchor is not None:owner=anchor
    else:
        # Comma-delimited lexical adjectives qualify the same nominal. They
        # cannot turn punctuation into part of an opaque category label.
        # Appositive names and unrecognized modifiers keep their ambiguity.
        original_article=owner_words[:1] if owner_words and owner_words[0].lower() in {'the','a','an'} else []
        nominal=owner_words[1:] if original_article else owner_words
        if ',' in nominal:
            chunks=[];start=0
            for stop in [j for j,w in enumerate(nominal) if w==',']+[len(nominal)]:
                chunks.append(nominal[start:stop]);start=stop+1
            lexical=set(g.w.seed['properties'])|set(g.w.seed.get('phase_descriptors',{}))
            if not chunks[-1] or any(len(chunk)!=1 or chunk[0].lower() not in lexical for chunk in chunks[:-1]):return None
            modifiers=[chunk[0] for chunk in chunks[:-1]];owner_words=original_article+chunks[-1]
        label=' '.join(w.lower() for w in owner_words if w.lower() not in {'the','a','an'})
        owner=g.np(owner_words,text,concept=True,as_kind=not g.w.candidates(label),allow_new=False,allow_label=True)
    known=g.w.seed['dimensions'].get(dimension,{})
    if known.get('unit'):
        from .transitions import state_value
        try:node=atom('state',subject=owner,dimension=dimension,value=state_value(g.w.seed,dimension,value))
        except Gap:node=None
    else:node=None
    annotation_node=None
    if node is None:
        node=atom('unresolved_property',subject=owner,surface=dimension,value=value,
                  **({'alternate_value':annotation} if annotation is not None else {}))
    elif annotation is not None:
        from .reading import open_attachment
        annotation_node=open_attachment(owner,words[i+1:],'measurement_annotation',value=annotation)
    # Predicate negation cannot capture an independently supplied nominal
    # property or turn a negated value into a negated conjunction. Numeric
    # annotations remain uninterpreted source attachments, not equalities.
    if negative:node=Form('not',(node,))
    extras=([annotation_node] if annotation_node is not None else [])+[g.pred(owner,['is',word],text,scoped=True) for word in modifiers]
    if extras:node=Form('and',tuple([node]+extras))
    g.w.focus=owner if isinstance(owner,Ref) else None
    return (Form('past',(node,)) if low[i] in {'was','were'} else node),False


@traced('composition','words')
def compose(g,words,text,query=False,depth=0,anchor=None):
    """Return None if no new operator is involved; otherwise a native meaning.
    Explicit modifiers take precedence over an opaque unknown action.
    """
    if depth>12:raise Gap('composition_depth')
    low=[w.lower() for w in words]
    seed=g.w.seed
    connectors=dict(seed.get('clause_connectors',{'if':'if','unless':'unless','before':'before','after':'after','while':'while','when':'while','but':'contrast','although':'contrast','though':'contrast'}))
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
    if (not query and anchor is not None and not g.w.chronological
            and getattr(g.w,'continuous_partial',False) and len(words)>2
            and low[0].isalpha() and low[0].endswith('ly') and low[0] not in g.w.forms
            and low[1] in g.w.forms):
        # The modifier's meaning is unknown, but its governed predicate is
        # explicitly adjacent. Preserve that whole predicate under an opaque
        # local governor; independent conjuncts need not inherit its scope.
        # This deliberately makes no factive inference about "nearly" or a
        # reporting modifier and does not guess a manner/frequency sense.
        from .reading import open_attachment
        node,occ=child(words[1:])
        if occ:node=Form('past',(node,))
        return open_attachment(anchor,words[:1],'source_predicate_modifier_scope',content=node),False
    if not query and anchor is None and not g.w.chronological:
        # A fronted equative modifier owns a bounded comparison phrase,
        # not a temporal subordinate ending at the next sentence comma.
        # Keep its exact missing meaning around the independently decoded
        # matrix; a homographic verb in the comparison is not its root.
        if low[0]=='as' and 'as' in low[2:]:
            marker=low.index('as',2)
            from .language import PRONOUN,BE,HAVE,AUX,FUNCTION_WORDS
            adjective=low[1:marker]
            if adjective and not any(w in FUNCTION_WORDS|PRONOUN|BE|HAVE|AUX|set(seed['modal_forms']) for w in adjective):
                cuts=[]
                for cut in range(marker+2,len(words)-1):
                    if low[cut]==',':
                        cuts=[(cut,cut+1)];break
                    if low[cut] in PRONOUN:
                        cuts=[(cut,cut)];break
                if cuts:
                    end,start=cuts[0]
                    comparison=low[marker+1:end]
                    if comparison and not any(w in PRONOUN|BE|HAVE|AUX|set(seed['modal_forms'])|{',',';','if','because','but'} for w in comparison):
                        from .reading import open_attachment
                        main,completed=child(words[start:])
                        if completed:main=Form('past',(main,))
                        return open_attachment(controlled_subject(main),words[:end],
                                               'comparison_adjunct_unresolved',content=main),False
        # A seeded relative time can be fronted or postposed without becoming
        # part of a participant's label. Preserve source-relative time and
        # narrated tense; there is no fabricated date or executed past event.
        times=seed.get('relative_temporal_adverbs',{})
        front=times.get(low[0],{});back=times.get(low[-1],{})
        first=front.get('scope')=='past_action' and not g.w.candidates(low[0])
        last=back.get('scope')=='past_action' and words[-1]==low[-1] and not g.w.candidates(low[-1])
        if first or last:
            if first and last:raise Gap('relative_time_attachment_ambiguous')
            marker=front if first else back
            body=words[1:] if first else words[:-1]
            if first and body[:1]==[',']:body=body[1:]
            if last and body[-1:]==[',']:body=body[:-1]
            if not body:raise Gap('relative_time_operand_missing')
            node,completed=child(body)
            if not (isinstance(node,Form) and node.op=='past'):node=Form('past',(node,))
            return qualified(node,time=Ref(f'{g.w.source}:{g.w.input_id}:{marker["label"]}','relative_time')),False
        # A preposed marked phrase can precede an explicit finite matrix
        # without a comma. Its words are not root-clause connectors merely
        # because one of them also has that grammatical use. Keep the entire
        # bounded prefix opaque; no spatial, causal or event-anaphor meaning
        # is supplied by this boundary recognition.
        from .language import PRONOUN,BE,HAVE,AUX
        if (low[0] in g.open_markers() and low[0] not in connectors
                and low[0] not in {'to','by'}):
            finite=BE|HAVE|AUX|set(g.w.forms)|set(seed['modal_forms'])
            cuts=[cut for cut in range(2,len(words)-1)
                  if low[cut] in PRONOUN and low[cut+1] in finite
                  and not any(w in PRONOUN|BE|HAVE|AUX|set(seed['modal_forms'])|{',',';'} for w in low[1:cut])]
            if len(cuts)==1:
                from .reading import open_attachment
                cut=cuts[0];main,completed=child(words[cut:])
                if completed:main=Form('past',(main,))
                return open_attachment(controlled_subject(main),words[:cut],
                                       'fronted_marker_scope_unresolved',content=main),False
    # Narrative order is owned by the source stream, not by an executed
    # episode. Reuse the existing boundary recognizer in nested predicates
    # as well as sentence-initial clauses; preserve every semantic scope.
    if not query and not g.w.chronological and getattr(g.w,'situated_reading',False):
        from .meaning_graph import narrative_prefix
        prefix=narrative_prefix(g.w,words)
        if prefix:return child(words[len(prefix):])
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
    if not query and anchor is None and low[0]=='like' and ',' in low:
        boundary=low.index(',')
        if boundary<2 or boundary==len(words)-1:raise Gap('analogy_operand_missing')
        main,occ=child(words[boundary+1:]);owner=controlled_subject(main)
        # A purpose/causal tree has a controller in its matrix.
        if owner is None and isinstance(main,Form) and main.op in {'purpose','means','because'}:owner=controlled_subject(main.args[0])
        if owner is None:raise Gap('analogy_subject_unresolved')
        before=g.w.fork();phrase=words[1:boundary]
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
        clause_forms={f:spec for spec in seed.get('clause_frames',{}).values() for f in spec['forms']}
        from .reading import speech_layout,utterance_chunks
        original_words,original_low=words,low
        layout=speech_layout(g.w,words,text,attachments=True)
        matrix_attachments=[];speech_islands=[]
        if layout is not None:
            actor_tokens,verb,address,content,q1,q2,matrix_attachments,speech_islands=layout
            words=[*actor_tokens,verb,q1,*content,q2];low=[w.lower() for w in words]
        for i in range(1,len(words)-1):
            spec=clause_forms.get(low[i])
            if not spec:continue
            if any(w in {'if','unless','before','after','because','while','when','but','although','though','which','who'} for w in low[:i]):continue
            perfect=low[i] in seed['completed_forms'] and low[i-1] in {'have','has','had'} and i>1
            end=i-1 if perfect else i
            if any(w in set(g.w.forms)|set(seed['modal_forms'])|{'is','are','was','were','has','have','had'} for w in low[1:end]):continue
            trial=g.w.fork();gg=type(g)(trial)
            started=False
            try:
                actor=gg.np(words[:end],text,expected='person',subject=True)
                from .relational import description_bearer
                actor_reference=description_bearer(trial,actor)
                started=True
                tail=words[i+1:];tail=tail[1:] if tail and tail[0].lower()=='that' else tail
                recipient=None
                if layout is not None and address:
                    recipient=gg.np(address,text,expected='person',allow_new=False)
                    source_owned=recipient in getattr(trial,'_source_speech_names',())
                    if recipient not in trial.entities or (trial.entities[recipient].provisional or trial.compatibility(recipient,'person') is not True) and not source_owned:raise Gap('speech_recipient_unresolved')
                # An explicitly addressed quotation owns its second-person
                # perspective. No inferred recipient, and no new witness in
                # the address or the utterance. The same native speech frame
                # retains the optional recipient role even for third-person content.
                if spec['frame']=='say' and tail and tail[0].lower()=='to':
                    cut=next((j for j,w in enumerate(tail) if w in {',',':'}),-1)
                    if cut>1 and len(tail)>cut+3 and (tail[cut+1],tail[-1]) in {('"','"'),('“','”'),("'","'")}:
                        recipient=gg.np(tail[1:cut],text,expected='person',allow_new=False)
                        if recipient not in trial.entities or trial.compatibility(recipient,'person') is not True:raise Gap('speech_recipient_unresolved')
                        tail=tail[cut+1:]
                quoted=layout is not None or len(tail)>2 and (tail[0],tail[-1]) in {('"','"'),('“','”'),("'","'")}
                outer_speaker,outer_addressee=trial.speaker,trial.addressee
                if quoted:
                    tail=tail[1:-1]
                    # Explicit vocative of a uniquely existing named person.
                    # No generic/recency-based addressee is inferred.
                    if ',' in tail:
                        cut=tail.index(',');label=' '.join(w.lower() for w in tail[:cut])
                        matches=[r for r,e in trial.entities.items() if e.label==label and e.display and not e.provisional and trial.compatibility(r,'person') is True]
                        if len(matches)==1:
                            if recipient is not None and recipient!=matches[0]:raise Gap('speech_recipient_conflict')
                            recipient=matches[0];tail=tail[cut+1:]
                    # A path-local hypothesis supplied by the situated reader is
                    # not an explicit address. It is evaluated only in a fork.
                    hint=getattr(trial,'_source_speech_recipient',None)
                    if recipient is None and hint is not None and hint[0] in {actor,actor_reference}:
                        recipient=hint[1]
                    trial.speaker=actor_reference;trial.addressee=recipient
                def speech_body(tokens,_):
                    if quoted and tokens[-1:]==['?']:
                        q,_=gg.decode_words(tokens[:-1],text,True)
                        return Form('question',(q,)),False
                    if quoted and tokens[-1:] in (['.'],['!'],[',']):tokens=tokens[:-1]
                    if quoted and recipient is not None:
                        directive=gg.instruction(tokens,text)
                        if directive is not None:return directive,False
                    return compose(gg,tokens,text,depth=depth+1) or gg.clause(tokens,text)
                # All utterances use the same local perspective. Each owns
                # its own force and can remain unresolved independently.
                parts=[];chunks=utterance_chunks(tail) if quoted else [tail]
                if len(speech_islands)>1:
                    # An attribution can interrupt one clause ("You are,"
                    # says Ada, "warm.") or separate independently open
                    # speech islands. Prefer a complete native reconstruction;
                    # failure falls back to the original islands and offsets.
                    separators={id(island[-1]) for island in speech_islands[:-1]
                                if island[-1:]==[',']}
                    joined=[token for token in tail if id(token) not in separators]
                    chunks=utterance_chunks(joined)
                    if len(chunks)==1:
                        before_speech=trial.fork()
                        try:
                            joined_node,joined_occ=speech_body(joined,actor)
                            from .language import unresolved
                            if unresolved(joined_node) or set(trial.entities)!=set(before_speech.entities):
                                raise Gap('interrupted_speech_open')
                            parts=[Form('past',(joined_node,)) if joined_occ else joined_node];chunks=[]
                        except Gap as exc:
                            trial.__dict__.update(before_speech.__dict__)
                            from .grounding import blocking_gap
                            if blocking_gap(exc):raise
                            retained={id(token) for token in tail}
                            chunks=[chunk for island in speech_islands
                                    for chunk in utterance_chunks([token for token in island if id(token) in retained])]
                prior_open=False
                for chunk in chunks:
                    # Reassert the local perspective after each speculative decode.
                    if quoted:trial.speaker=actor_reference;trial.addressee=recipient
                    part,completed=scoped_child(gg,speech_body,chunk,actor,'attributed_content',no_witness=True)
                    part=Form('past',(part,)) if completed else part
                    if layout is not None and len(chunks)>1:
                        from .language import unresolved
                        from .reading import open_attachment
                        # Reuse the fixed speaker/addressee after a gap, but do
                        # not promote an anaphor or definite description whose
                        # referent could have been introduced in that gap.
                        dependent={'he','she','it','they','him','her','them','his','hers','its','their','this','that','these','those','the','my','your','our','we','us','there','then','again','also','same'}
                        from .grounding import atoms as utterance_atoms
                        local_refs={v for a in utterance_atoms(part) for _,v in a.roles if isinstance(v,Ref) and v.sort=='entity'}
                        if unresolved(part) or prior_open and (any(w.lower() in dependent for w in chunk) or not local_refs<={actor_reference,recipient}):
                            part=open_attachment(actor,chunk,'attributed_utterance_open',content=part)
                            prior_open=True
                    parts.append(part)
                if not parts:raise Gap('empty_speech_content')
                body=parts[0] if len(parts)==1 else Form('and',tuple(parts))
                trial.speaker,trial.addressee=outer_speaker,outer_addressee
                node=atom(spec['frame'],subject=actor,**{spec['role']:body},**({'recipient':recipient} if recipient is not None else {}))
                trial.check_frame(node);trial.focus=actor_reference if isinstance(actor_reference,Ref) else None;g.w.__dict__.update(trial.__dict__)
                if matrix_attachments:
                    from .reading import open_attachment
                    if perfect:node=Form('past' if low[i-1]=='had' else 'perfect',(node,))
                    elif low[i] in seed['completed_forms']:node=Form('past',(node,))
                    for attachment in matrix_attachments:
                        node=open_attachment(actor,attachment,'attribution_modifier_scope',content=node)
                    return node,False
                if perfect:return Form('past' if low[i-1]=='had' else 'perfect',(node,)),False
                return node,low[i] in seed['completed_forms']
            except Gap as exc:
                if started:raise exc
        words,low=original_words,original_low
    if not query and not g.w.chronological:
        measured=measured_description(g,words,text,anchor=anchor)
        if measured is not None:return measured
    if not query and anchor is None and not g.w.chronological:
        boundary=expository_clause_boundary(g,words,text,depth)
        if boundary is not None:
            coordinated=coordinate_clauses(g,words,text,depth,anchor,boundaries=(boundary,))
            if coordinated is not None:return coordinated
        examples=expository_examples(g,words,text)
        if examples is not None:return examples
        examples=g.example_classification(words,text)
        if examples is not None:return examples
        quantity=qualitative_existence(g,words,text)
        if quantity is not None:return quantity
        topical=topical_description(g,words,text)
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
    earlier_connective=(purposes and any(w in connectors for w in low[:purposes[0]]))
    if not query and purposes and not earlier_connective:
        i=purposes[0]
        if i==0 or i==len(words)-1:raise Gap('purpose_operand_missing')
        # A preceding relative/supplement owns its following purpose. Decode
        # that attachment first, just as for the other clause connectives.
        if any(w in {'which','who','whom','that','('} for w in low[:i]):
            from .reading import structures
            structured=structures(g,words,text,depth,anchor,decode)
            if structured is not None:return structured
        left=words[:i-1] if words[i-1]==',' else words[:i]
        prior_references=set(g.w.interpretation_refs)
        main,occ=child(left)
        from .grounding import atoms
        functional=any(a.predicate in {'function','goal'} for a in atoms(main)) or getattr(g.w,'functional_scope',False)
        tail=words[i+2:] if low[i+1]=='that' else words[i+1:]
        if not tail:raise Gap('purpose_operand_missing')
        before=g.w.fork()
        previous={key:g.w.__dict__.get(key) for key in ('semantic_antecedents','functional_scope','generic_addressee')}
        present={key:key in g.w.__dict__ for key in previous}
        g.w.semantic_antecedents=main
        if functional:g.w.functional_scope=True
        # An explicit generic reader inside the controlling clause remains
        # the same scoped reader in its result. Reuse the actual nominal
        # binding receipt, not a document-wide assumption about every you.
        if 'generic_participant:person' in set(g.w.interpretation_refs)-prior_references:
            g.w.generic_addressee=True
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
        temporal_as=not g.w.chronological and low[0]=='as'
        if temporal_as:connectors['as']='while'
        level=0;positions=[];commas=[]
        for i,token in enumerate(low):
            if token=='(':level+=1
            elif token==')':level-=1
            elif level==0:
                if token in connectors:positions.append(i)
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
            prior_entities=set(g.w.entities)
            if i==0:
                if not commas:raise Gap('clause_boundary_unresolved')
                end=commas[0];condition_words=words[1:end];main_words=words[end+1:]
                if op=='if' and getattr(g.w,'instructional_scope',False) and main_words[:1] and main_words[0].lower()=='then':main_words=main_words[1:]
                previous=g.w.__dict__.get('descriptive_scope');had='descriptive_scope' in g.w.__dict__
                generic_you=(not g.w.chronological and low[0] in {'when','while','as'} and g.w.speaker is None and g.w.addressee is None and condition_words[:1] and condition_words[0].lower()=='you' and main_words[:1] and main_words[0].lower()=='you')
                # Exploratory descriptive reading: temporal scope has its own
                # local participants, independent of a causal/conditional rule.
                open_temporal=(not g.w.chronological and getattr(g.w,'_decode_scoped_operations',False)
                               and low[0] in {'when','while'})
                from .language import explicit_past_surface
                narrated_temporal=(low[0] in {'when','while','as'} and not g.w.chronological
                    and any(w.lower() in {'was','were','had','did'} or explicit_past_surface(g.w,w.lower())
                            for w in condition_words))
                generic_temporal=temporal_as or generic_you or open_temporal or narrated_temporal
                old_generic=g.w.__dict__.get('generic_addressee');had_generic='generic_addressee' in g.w.__dict__
                generic_rule=(op in {'if','unless'} and not g.w.chronological and not prior_entities
                              and not getattr(g.w,'instructional_scope',False) and g.w.speaker is None and g.w.addressee is None)
                prior_rule=g.w.__dict__.get('generic_condition_scope');had_rule='generic_condition_scope' in g.w.__dict__
                if generic_temporal or generic_rule:g.w.descriptive_scope=True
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
                        condition,co=scoped_child(g,decode,condition_words,None,'condition',no_witness=generic_temporal)
                        # An open action exposes participant identities locally.
                        # Only explicit references may bind its consequence;
                        # another indefinite noun is not the same participant.
                        local=()
                        if (op=='if' or open_temporal) and not co and not g.w.chronological and isinstance(condition,Atom) and (condition.predicate=='unresolved_action' or condition.predicate in seed['frames'] or getattr(g.w,'_decode_scoped_operations',False) and condition.predicate=='unresolved_property'):
                            # Known and open actions share the same local participant scope.
                            values=tuple(v for k,v in condition.roles if k!='surface' and k not in seed['frames'].get(condition.predicate,{}).get('constant_roles',{}))
                            if all(isinstance(v,Ref) and v.sort=='kind' for v in values) and len(set(values))==len(values):local=values
                        if op=='if' and not co and getattr(g.w,'instructional_scope',False):
                            local=tuple(sorted(set(local)|instructional_participants(g.w,condition),key=repr))
                        prior=g.w.__dict__.get('conditional_participants');had_local='conditional_participants' in g.w.__dict__
                        if local:g.w.conditional_participants=local
                        try:
                            if getattr(g.w,'_defer_source_matrix',False) and narrated_temporal:
                                from .reading import open_attachment
                                main,mo=open_attachment(anchor,main_words,'matrix_reference_dependency_open'),False
                            else:main,mo=scoped_child(g,decode,main_words,anchor,'matrix',no_witness=generic_temporal or bool(local))
                        finally:
                            if had_local:g.w.conditional_participants=prior
                            else:g.w.__dict__.pop('conditional_participants',None)
                finally:
                    if had:g.w.descriptive_scope=previous
                    else:g.w.__dict__.pop('descriptive_scope',None)
                    if had_generic:g.w.generic_addressee=old_generic
                    else:g.w.__dict__.pop('generic_addressee',None)
                    if had_rule:g.w.generic_condition_scope=prior_rule
                    else:g.w.__dict__.pop('generic_condition_scope',None)
                if generic_temporal:
                    if set(g.w.entities)!=prior_entities:raise Gap('generic_temporal_scope_unresolved')
                    if narrated_temporal and (co or isinstance(condition,Form) and condition.op=='past'):
                        # A past finite temporal subordinate describes a
                        # source occurrence/state even if its matrix remains
                        # open. Retain the temporal attachment, independently
                        # retain that assertion, and never turn it into a
                        # generic law or a causal explanation. A surface
                        # participle ("is closed") is not past evidence: the
                        # decoded condition must itself own the tense.
                        condition=Form('past',(condition,)) if co else condition
                        main=Form('past',(main,)) if mo else main
                        link=Form('while',(qualified(main),qualified(condition)))
                        return Form('and',(link,condition)),False
                    if co or mo:raise Gap('generic_temporal_scope_unresolved')
                    g.w.interpretation_refs.append('generic_temporal_association:causality_unasserted')
                    return Form('generic',(Form('while',(qualified(main),qualified(condition))),)),False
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
                    return Form(op,(b,a)),False
                return Form(op,(a,b)),False
            def factual(n):
                return not scope_root(n) or isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate in {'state','isa','in','has'}
            if op!='contrast' and (not factual(main) or not factual(condition)):raise Gap('clause_scope_unresolved')
            return Form(op,(qualified(main,mo),qualified(condition,co))),False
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
    if not query and not g.w.chronological:
        # Native entity-valued nested operands own their restrictors. The
        # root-relative dispatcher must not take a relative away from such
        # a role. Reuse the native nominal and predicate composers, checking
        # the resulting tree rather than guessing the owner from proximity.
        relatives=[i for i,w in enumerate(low) if w in {'who','which','that'}]
        frames={name for name,spec in seed['frames'].items() if spec.get('describe_nested')}
        phrase_frames={surface for phrase,surface in seed.get('predicate_phrases',{}).items()
                       if g.w.forms.get(surface) in frames and all(part in low[:relatives[0]] for part in phrase.split())} if relatives else set()
        example_relative=(relatives and relatives[0]>1 and low[relatives[0]-1]==','
                          and ('like' in low[:relatives[0]] or any(low[i:i+2]==['such','as'] for i in range(relatives[0]-1))))
        forbidden={'(',')',';','or','if','unless','because','although','but','not','never'}|({','} if not example_relative else set())
        if relatives and (phrase_frames or any(g.w.forms.get(w) in frames for w in low[:relatives[0]])) and not any(w in forbidden for w in low[:relatives[0]]):
            from .grounding import constraints, conceptual_operand, resolve, atoms
            from .transitions import role_types
            from .reasoning import free_vars
            trial=g.w.fork();gg=type(g)(trial)
            try:
                n,o=gg.clause(words,text) if anchor is None else gg.anchored(anchor,words,text)
                n=resolve(trial,n,occurrence=o)
                if not o and not free_vars(n) and constraints(trial,n) and trial.entities==g.w.entities and trial.claims==g.w.claims and trial.history==g.w.history and trial.events==g.w.events:
                    nested=[]
                    for parent in atoms(n):
                        if parent.predicate not in frames:continue
                        roles=role_types(seed['frames'][parent.predicate])
                        nested.extend(value for role,value in parent.roles if roles.get(role) not in {None,'meaning','reference'} and role!='subject' and conceptual_operand(trial,value))
                    if any(a.predicate=='restricted' for v in nested for a in atoms(v)):
                        g.w.__dict__.update(trial.__dict__);return n,False
            except Gap as exc:
                if str(exc) in {'ambiguous_reference','binding_budget','clause_meaning_ambiguous','composition_depth','token_budget'}:raise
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
    if 'because' in low and not query:
        i=low.index('because')
        if i==0 or i==len(words)-1 or low[i+1]=='of':raise Gap('cause_argument_unresolved')
        a,ao=scoped_child(g,decode,words[:i],anchor,'effect')
        from .language import unresolved
        if unresolved(a) and not independent_child(words[i+1:]):
            from .reading import partial
            b,bo=partial(None,words[i+1:],'dependent_cause_unresolved')
            return Form('because',(qualified(a,ao),qualified(b,bo))),False
        previous=getattr(g.w,'generic_antecedents',None)
        g.w.generic_antecedents=participant_kinds(g.w,a)
        try:b,bo=scoped_child(g,decode,words[i+1:],None,'cause')
        finally:
            if previous is None:g.w.__dict__.pop('generic_antecedents',None)
            else:g.w.generic_antecedents=previous
        # An explicit explanation may explain a scoped inability or belief.
        # The situation compiler keeps those children scoped.
        return Form('because',(qualified(a,ao),qualified(b,bo))),False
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
        coordinated=coordinate_clauses(g,words,text,depth,anchor)
        if coordinated is not None:return coordinated
    # Method and purpose take a native action with the same subject. A
    # prepositional 'to' with an entity is still handled by the original frame.
    if not query:
        for i in range(2,len(words)-1):
            op=low[i]; following=low[i+1]
            # A postposed instrumental participle shares the matrix controller.
            # Test the complete left operand first; do not turn a noun's
            # reduced relative into an instrumental action by token matching.
            if (op=='using' and low[i-1]!='by' or op=='by' and following=='using') and not g.w.chronological and not any(w in {'which','who','that'} for w in low[:i]):
                trial=g.w.fork();gg=type(g)(trial)
                try:
                    left=words[:i-1] if words[i-1]==',' else words[:i]
                    a,ao=compose(gg,left,text,depth=depth+1,anchor=anchor) or (gg.anchored(anchor,left,text) if anchor is not None else gg.clause(left,text))
                    body=a
                    while isinstance(body,Form) and body.op=='exists':body=body.args[0]
                    owner=dict(body.roles).get(seed['frames'].get(body.predicate,{}).get('surface_subject','subject')) if isinstance(body,Atom) else None
                    from .language import unresolved
                    if (ao or not isinstance(body,Atom) or body.predicate not in seed['frames'] or unresolved(a)
                        or not isinstance(owner,Ref) or owner.sort!='kind' or set(trial.entities)!=set(g.w.entities)):
                        continue
                    b=gg.pred(owner,[seed['gerunds']['using']]+words[i+(2 if op=='by' else 1):],text,scoped=True)
                    from .grounding import resolve
                    b=resolve(trial,b);trial.holes.clear()
                    if unresolved(b) or set(trial.entities)!=set(g.w.entities):continue
                    candidate=Form('means',(qualified(a),qualified(b)))
                except Gap:continue
                # Without the explicit 'by' marker, a following participle
                # may instead restrict a nominal argument. Compare complete
                # readings transactionally; a plausible nested restriction is
                # not evidence that the matrix controller performs the method.
                if op=='using':
                    other=g.w.fork();og=type(g)(other)
                    try:
                        n,o=og.anchored(anchor,words,text) if anchor is not None else og.clause(words,text)
                    except Gap as exc:
                        if exc.detail.get('resolution_status') in {'ambiguous','exhausted'}:raise
                    else:
                        if not unresolved(n) and semantic_key(n)!=semantic_key(candidate):
                            raise Gap('instrumental_attachment_ambiguous',{'resolution_status':'ambiguous','alternatives':[{'meaning':encode_meaning(candidate),'occurrence':False},{'meaning':encode_meaning(n),'occurrence':o}]})
                g.w.__dict__.update(trial.__dict__)
                return candidate,False
            # The original modal/intent operator owns its infinitival complement.
            if op=='to':
                prefix=[w for w in low[:i+1] if w!='not']
                from .language import modal_phrases
                phrases=[p.split() for p in modal_phrases(seed)]
                if prefix[-2] in set(seed['intent_forms'])|{'used'} or any(prefix[-len(p):]==p for p in phrases):continue
                if any(prefix[j] in seed.get('resource_need_forms',()) and prefix[j+1] in {'a','an'} and 'to' not in prefix[j+2:-1] for j in range(len(prefix)-3)):continue
                # A declared controller owns its first complement boundary.
                # Claiming it as purpose would discard an already grounded
                # causal/other higher-order relationship.
                owned=False
                for spec in seed.get('complement_operators',{}).values():
                    if spec.get('content')!='controlled_clause' or op not in spec.get('marker',()):continue
                    for j in range(i if spec.get('implicit_controller') else i-1):
                        if low[j] in spec['forms'] and not any(w in spec['marker'] for w in low[j+1:i]):owned=True
                if owned:continue
            if not (op=='by' and following in seed.get('gerunds',{}) or op=='to' and following in g.w.forms):continue
            a,ao=child(words[:i]);s=controlled_subject(a) if op=='to' else subject(a)
            if s is None or op=='by' and scope_root(a):raise Gap('embedded_scope_unresolved')
            tail=words[i+1:];tail=[seed.get('gerunds',{}).get(following,following)]+tail[1:]
            scoped=a;binders=False
            while isinstance(scoped,Form) and scoped.op in PURPOSE_SCOPES:
                binders|=scoped.op=='exists';scoped=scoped.args[0]
            if binders and any(w.lower() in {'it','them','its','their'} for w in tail):
                raise Gap('scoped_purpose_reference_unresolved')
            def decode_purpose(tokens,owner):
                b=g.pred(owner,tokens,text,query=False,scoped=op=='to')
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


def wh(g,words,text):
    low=[w.lower() for w in words];q=low[0]
    quantity=qualitative_existence(g,words,text,query=True)
    if quantity is not None:return quantity
    if q not in {'who','what','when','why','how','where'} or len(words)<3:return None
    # A question's missing role belongs to its matrix, before a trailing
    # subordinate clause. Decode that matrix with the ordinary WH adapter,
    # then retain the condition with the same scoped operand constructor as
    # a source. An ungrounded reduced predicate keeps its exact span; it does
    # not become the answer slot or a bare assertion about the controller.
    if not g.w.chronological:
        connectors=g.w.seed.get('clause_connectors',{'if':'if','unless':'unless','before':'before','after':'after','while':'while','when':'while','but':'contrast','although':'contrast','though':'contrast'})
        level=0;cuts=[]
        for i,w in enumerate(low[2:],2):
            if w=='(':level+=1
            elif w==')':level-=1
            elif not level and w in connectors and connectors[w] in {'if','unless','while','before','after'}:cuts.append(i)
        if (len(cuts)==1 and cuts[0]<len(words)-1
                and not any(w in {'which','who','whom','that'} for w in low[2:cuts[0]])):
            i=cuts[0];trial=g.w.fork();gg=type(g)(trial)
            matrix=wh(gg,words[:i],text)
            if matrix is not None:
                main,occ=matrix
                if occ:raise Gap('question_matrix_occurrence_unresolved')
                owner=controlled_subject(main);tail=words[i+1:]
                def condition(tokens,controller):
                    verb=trial.seed.get('gerunds',{}).get(tokens[0].lower())
                    if verb is not None and controller is not None:
                        return gg.pred(controller,[verb]+tokens[1:],text,True,True),False
                    return gg.clause(tokens,text,True)
                subordinate,completed=scoped_child(gg,condition,tail,owner,'query_condition',no_witness=True)
                if completed:subordinate=Form('past',(subordinate,))
                op=connectors[low[i]]
                node=(Form(op,(subordinate,main)) if op in {'if','unless'} else
                      Form(op,(qualified(main),qualified(subordinate))))
                g.w.__dict__.update(trial.__dict__)
                return node,False
    if q in {'why','how','when','where'} and low[1] in g.w.seed['modal_forms']:
        # The ordinary inverted query constructs the whole modal operand.
        # Asking for its reason/method does not strip capability, permission,
        # obligation or an unresolved modal sense from that target.
        trial=g.w.fork();gg=type(g)(trial)
        node,occ=gg.decode_words(words[1:],text,True)
        if occ:raise Gap('modal_question_occurrence_unresolved')
        g.w.interpretation_refs.extend(trial.interpretation_refs)
        return selection(node,q),False
    if q in {'who','what'} and low[1] in {'is','are','was','were','am'}:
        def participle(word):
            return word in g.w.seed.get('passive_forms',()) or word.isalpha() and word.endswith('ed') and word not in g.w.forms and word not in g.w.seed['properties']
        option=None
        if len(words)>4 and low[-1]=='by' and participle(low[-2]):
            option=words[2:-2]+[words[1]]+words[-2:]+[ANSWER]
        elif len(words)>4 and low[3]=='by' and participle(low[2]):
            option=[ANSWER,words[1]]+words[2:]
        if option is not None:
            trial=g.w.fork();node,occ=type(g)(trial).clause(option,text,True)
            from .reasoning import free_vars
            if not any(v.name=='answer' for v in free_vars(node)):raise Gap('passive_wh_role_missing')
            g.w.interpretation_refs.extend(trial.interpretation_refs)
            if isinstance(node,Form) and node.op=='past':return node,False
            return selection(node,q,mode='occurrence' if occ or low[1] in {'was','were'} else None),False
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
    if q=='how' and low[1] in {'many','much','long','old'}:return None
    if q=='what' and low[1] in g.w.seed['modal_forms'] and low[-3:]==['be','used','for']:
        s=g.np(words[2:-3],text,query=True)
        content=atom('function',subject=s,content=Var('answer','meaning'))
        sense=g.w.seed.get('functional_modal_senses',{}).get('function',{}).get(low[1],g.w.seed['modal_forms'][low[1]])
        if sense=='modal_unspecified':return atom('modal_unspecified',form=low[1],content=content),False
        return Form(sense,(content,)),False
    if q in {'who','what'} and low[1] in g.w.seed['modal_forms']:
        # The missing participant stays inside the original modal meaning.
        # Native modal resolution decides the sense; no performed act follows.
        base=words[2:];finite=set(g.w.forms)|{'is','are','be','has','have','not'}
        options=[]
        if base and (base[0].lower() in finite or 1 in g.open_clause_cuts([ANSWER]+base)):
            options.append([ANSWER,words[1]]+base)
        open_cuts=set(g.open_clause_cuts(base+[ANSWER]))
        for i in range(1,len(base)):
            if base[i].lower() in finite or i in open_cuts:options.append(base[:i]+[words[1]]+base[i:]+[ANSWER])
        candidates=[]
        from .reasoning import free_vars
        for option in options:
            trial=g.w.fork()
            try:
                node,occ=type(g)(trial).clause(option,text,True)
                if not occ and any(v.name=='answer' for v in free_vars(node)):candidates.append((node,trial))
            except Gap:pass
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
    if q=='where' and low[1] in {'is','are'}:return None
    aux=low[1];past=aux=='did';options=[]
    if aux in {'did','do','does'}:
        base=words[2:]
        if q in {'who','what'}:
            # The missing argument occupies a typed role in the same frame.
            if base and (base[0].lower() in g.w.forms or 1 in g.open_clause_cuts([ANSWER]+base)):options.append([ANSWER]+base)
            if base:options.append(base+[ANSWER])
        else:options.append(base)
    elif aux in {'is','are','am','was','were'} and q in {'why','how','when','where'}:
        for i in range(1,len(words)-2):options.append(words[2:2+i]+[words[1]]+words[2+i:])
    elif q in {'who','what'}:
        options.append([ANSWER]+words[1:]);past=aux in g.w.seed['completed_forms']
    else:return None
    # Supply missing frame arguments as typed query variables, not invented facts.
    # At most three trailing roles may be omitted. Each has its own variable;
    # source/destination omissions must never force those roles to be equal.
    expanded=[]
    for opt in options:
        expanded.append((opt,q))
        for i,w in enumerate(opt):
            phrase=next((v for k,v in g.w.seed.get('predicate_phrases',{}).items() if [t.lower() for t in opt[i:]]==k.split()),None)
            frame=g.w.forms.get(phrase or w.lower())
            if not frame:continue
            pattern=g.w.seed['frames'][frame]['pattern']
            if not pattern or not isinstance(pattern[-1],str):continue
            role=pattern[-1];expected=g.w.seed['frames'][frame]['roles'][role]
            if q=='where' and expected!='place':continue
            # Preserve the previous final-role completion, including a query
            # that already supplied its separator. Exact parses still win.
            slot=ANSWER if q=='where' else '\0@missing:'+role
            for suffix in ([slot], [pattern[-2][0],slot] if len(pattern)>1 and isinstance(pattern[-2],list) else [slot]):
                if len(opt)+len(suffix)<=80:expanded.append((opt+suffix,'what' if q=='where' else q))
            suffix=[];position=len(pattern)-1
            for count in range(3):
                if position<0 or not isinstance(pattern[position],str):break
                omitted=pattern[position]
                if omitted not in g.w.seed['frames'][frame]['roles']:break
                variable=ANSWER if q=='where' and count==0 else '\0@missing:'+omitted
                part=[variable];position-=1
                if position>=0 and isinstance(pattern[position],list):
                    if not pattern[position]:break
                    part=[pattern[position][0]]+part;position-=1
                suffix=part+suffix
                if len(opt)+len(suffix)<=80:expanded.append((opt+suffix,'what' if q=='where' else q))
    successes=[];exact=[]
    for opt,facet in expanded:
        trial=g.w.fork();gg=type(g)(trial)
        try:
            n,occ=gg.clause(opt,text,True)
            if q=='where' and facet=='where' and isinstance(n,Atom):
                # A declared optional place operand remains part of the
                # native action (including its lexical defaults). It is not
                # an unrelated situation-level location qualifier.
                from .transitions import role_types
                from .language import lexical_frame
                contract=trial.seed['frames'].get(n.predicate,{})
                roles=dict(n.roles);types=role_types(contract)
                places=[role for role in contract.get('selection_facets',{}).get('place',())
                        if role not in roles and types.get(role)=='place']
                if len(places)>1:raise Gap('wh_place_role_ambiguous')
                if places:
                    n=lexical_frame(trial,None,n.predicate,{**roles,places[0]:Var('answer','any')})
                    facet='what'
            from .reasoning import free_vars
            if facet in {'who','what'} and not any(v.name=='answer' for v in free_vars(n)):continue
            if q in {'who','what'} and (past or occ):mode='occurrence'
            else:mode='occurrence' if past or occ else 'assertion' if q in {'why','how'} and aux in {'is','are','am','was','were'} else None
            if isinstance(n,Atom) and n.predicate=='happen' and isinstance(dict(n.roles).get('subject'),Ref) and dict(n.roles)['subject'].sort=='kind':mode='generic'
            signed=n.args[0] if isinstance(n,Form) and n.op=='not' else n
            owner=subject(signed)
            current=facet in {'why','how'} and aux in {'is','are','am'} and isinstance(owner,Ref) and owner.sort!='kind'
            # In a descriptive source, past information is represented by
            # the native past wrapper, not an executed situation occurrence.
            # Select the exact role under that wrapper. Actual scene/event
            # queries retain the original situation selector.
            if (past and not occ and not g.w.chronological and isinstance(n,Atom)
                    and facet in {'who','what','where'} and q in {'who','what','where'}
                    and any(isinstance(v,Ref) and v.sort=='kind' for _,v in n.roles)
                    and not any(isinstance(v,Ref) and v.sort in {'entity','agent'} for _,v in n.roles)
                    and any(v.name=='answer' for v in free_vars(n))):
                candidate=Form('past',(atom(n.predicate,**{k:Var(v.name,'any') if isinstance(v,Var) and v.sort=='entity' else v for k,v in n.roles}),))
            else:candidate=selection(n,facet,mode=mode,current=current)
            successes.append((candidate,trial))
            if opt in options:exact.append((candidate,trial))
        except Gap:continue
    if exact:successes=exact
    if not successes:raise Gap('wh_meaning_unresolved')
    if len({semantic_key(n) for n,_ in successes})!=1:raise Gap('wh_meaning_ambiguous')
    n,trial=successes[0];g.w.interpretation_refs.extend(trial.interpretation_refs)
    return n,False
