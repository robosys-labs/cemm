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
def scoped_child(g,decode,tokens,owner,role,*,no_witness=False):
    """Attempt one owned operand transactionally. A failure retains a typed
    hole at this boundary, never a fabricated effect or a flattened assertion.
    Resource limits and live binding ambiguity remain explicit gaps.
    """
    before=g.w.fork()
    try:
        node,occ=decode(tokens,owner)
        if no_witness and set(g.w.entities)!=set(before.entities):raise Gap('scoped_witness_unresolved')
        return node,occ
    except Gap as exc:
        g.w.__dict__.update(before.__dict__)
        if str(exc) in {'ambiguous_reference','binding_budget','incompatible_bindings','clause_meaning_ambiguous','composition_depth','token_budget'}:raise
        from .reading import partial
        return partial(owner,tokens,role+':'+str(exc))


def independent_child(words):
    """A missing sibling cannot license resolving an anaphor against stale
    context. Require an explicit operand and no dependent reference before
    recovering a different clause after an unresolved antecedent.
    """
    from .language import PRONOUN
    dependent=PRONOUN|{'my','your','his','her','its','our','their','this','that','these','those','former','latter','there','such','the'}
    return bool(words) and not any(w.lower() in dependent for w in words)


@traced('composition','words')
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
        for i in range(1,len(words)-1):
            spec=clause_forms.get(low[i])
            if not spec:continue
            if any(w in {'if','unless','before','after','because','while','when','but','although','though','which','who'} for w in low[:i]):continue
            if any(w in set(g.w.forms)|set(seed['modal_forms'])|{'is','are','was','were','has','have','had'} for w in low[1:i]):continue
            trial=g.w.fork();gg=type(g)(trial)
            started=False
            try:
                actor=gg.np(words[:i],text,expected='person',subject=True)
                started=True
                tail=words[i+1:];tail=tail[1:] if tail and tail[0].lower()=='that' else tail
                quoted=len(tail)>2 and (tail[0],tail[-1]) in {('"','"'),('“','”'),("'","'")}
                outer_speaker,outer_addressee=trial.speaker,trial.addressee
                if quoted:
                    tail=tail[1:-1];trial.speaker=actor;trial.addressee=None
                before=set(trial.entities)
                body,completed=compose(gg,tail,text,depth=depth+1) or gg.clause(tail,text)
                if set(trial.entities)!=before:raise Gap('attributed_witness_unresolved')
                if completed:body=Form('past',(body,))
                trial.speaker,trial.addressee=outer_speaker,outer_addressee
                node=atom(spec['frame'],subject=actor,**{spec['role']:body})
                trial.check_frame(node);trial.focus=actor;g.w.__dict__.update(trial.__dict__)
                return node,low[i] in seed['completed_forms']
            except Gap as exc:
                if started:raise exc
    if not query and anchor is None and not g.w.chronological:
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
                generic_temporal=temporal_as or generic_you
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
                            try:condition,co=scoped_child(g,decode,['\0local_subject']+condition_words[1:],None,'temporal_condition',no_witness=True)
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
                        if op=='if' and not co and not g.w.chronological and isinstance(condition,Atom) and (condition.predicate=='unresolved_action' or condition.predicate in seed['frames']):
                            # Known and open actions share the same local participant scope.
                            values=tuple(v for k,v in condition.roles if k!='surface' and k not in seed['frames'].get(condition.predicate,{}).get('constant_roles',{}))
                            if all(isinstance(v,Ref) and v.sort=='kind' for v in values) and len(set(values))==len(values):local=values
                        if op=='if' and not co and getattr(g.w,'instructional_scope',False):
                            local=tuple(sorted(set(local)|instructional_participants(g.w,condition),key=repr))
                        prior=g.w.__dict__.get('conditional_participants');had_local='conditional_participants' in g.w.__dict__
                        if local:g.w.conditional_participants=local
                        try:main,mo=scoped_child(g,decode,main_words,anchor,'matrix',no_witness=generic_temporal or bool(local))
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
                    if co or mo or set(g.w.entities)!=prior_entities:raise Gap('generic_temporal_scope_unresolved')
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
                prior_scope=g.w.__dict__.get('descriptive_scope');had_scope='descriptive_scope' in g.w.__dict__
                if generic_when or generic_exception:g.w.descriptive_scope=True
                prior_local=g.w.__dict__.get('conditional_participants');had_local='conditional_participants' in g.w.__dict__
                if op=='if' and not mo and getattr(g.w,'instructional_scope',False):
                    g.w.conditional_participants=tuple(sorted(instructional_participants(g.w,main),key=repr))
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
        if 'and' in low and 'or' in low:raise Gap('coordination_scope_ambiguous')
        finite={'is','are','was','were','has','have'}|set(g.w.forms)|set(seed['modal_forms'])
        for i in range(1,len(words)-1):
            if low[i] not in {'and','or'}:continue
            right=words[i+1:]; shared=low[i+1] in finite
            if not shared and len(right)>1 and re.fullmatch(r'[a-z]+(?:ed|s)',low[i+1]) and (low[i+2] in {'a','an','the','he','she','it','him','her'} or right[1][:1].isupper()):shared=True
            if not shared and not any(w in finite for w in low[i+2:]) and not g.open_clause_cuts(right):continue
            trial=g.w.fork();gg=type(g)(trial)
            prior_joint=getattr(trial,'joint_binding',False)
            if shared:trial.joint_binding=True
            def decode_trial(tokens,owner):
                return compose(gg,tokens,text,depth=depth+1,anchor=owner) or (gg.anchored(owner,tokens,text) if owner is not None else gg.clause(tokens,text))
            try:
                left=words[:i-1] if words[i-1]==',' else words[:i]
                if low[i]=='and' and words[i-1]==',' and not shared and anchor is None and independent_child(right):
                    a,ao=scoped_child(gg,decode_trial,left,None,'coordinated_clause')
                else:a,ao=decode_trial(left,anchor)
                owner=subject(a) if shared else None
                if shared and (owner is None or scope_root(a)):continue
                before_right=trial.fork()
                try:b,bo=decode_trial(right,owner)
                except Gap as exc:
                    # An explicit repeated episode participant and finite
                    # predicate is also a full-clause boundary. Preserve the
                    # first scoped proposition; do not promote its body.
                    explicit=(anchor is None and trial.chronological and len(right)>1
                              and right[0].lower() in {'i','you'} and right[1].lower() in finite)
                    if low[i]!='and' or shared or (not explicit and (words[i-1]!=',' or scope_root(a))):raise
                    trial.__dict__.update(before_right.__dict__)
                    from .reading import partial
                    owner=trial.speaker if explicit and right[0].lower()=='i' else trial.addressee if explicit else None
                    b,bo=partial(owner,right,'coordinated_clause:'+str(exc))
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
                if str(exc) in {'ambiguous_reference','binding_budget','incompatible_bindings'}:raise
                continue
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


def named_situation_question(g, noun):
    """Select the content of a named situation, with both premises in the proof."""
    if noun[:1] in (['a'], ['an'], ['the']):
        noun = noun[1:]
    label = ' '.join(noun)
    from .discourse_reference import naming_readings
    readings = list(naming_readings(g.w, label, g.w.step))
    names = {node for node, _, status, _ in readings if status != 'disputed'}
    refs = {dict(node.roles)['subject'] for node in names}
    if not any(ref.sort in {'event', 'situation'} for ref in refs):
        return None
    confirmed = {node for node, _, status, _ in readings if status == 'named'}
    if (any(dict(node.roles)['subject'].sort not in {'event','situation'} for node in confirmed)
            or g.w.candidates(label) or label in g.w.seed['kinds']):
        raise Gap('ambiguous_designation:'+label)
    ref = next(iter(refs)) if len(refs) == 1 and confirmed else Var('@referent', 'any')
    if isinstance(ref, Var) and any(status == 'disputed' for _, _, status, _ in readings):
        raise Gap('ambiguous_designation:'+label)
    spellings = {dict(node.roles)['label'] for node in names}
    if len(spellings) != 1:
        raise Gap('ambiguous_designation:'+label)
    name = atom('designation', subject=ref, label=spellings.pop())
    situation = atom('situation_content', id=ref, content=Var('answer','meaning'))
    return Form('and', (name, situation))


def wh(g,words,text):
    low=[w.lower() for w in words];q=low[0]
    quantity=qualitative_existence(g,words,text,query=True)
    if quantity is not None:return quantity
    if q not in {'who','what','when','why','how','where'} or len(words)<2:return None
    if len(words)==2:
        frame=g.w.seed['frames'].get(g.w.forms.get(low[1]),{})
        bound=g.w.seed.get('surface_role_defaults',{}).get(low[1],{}).get('bound_meaning')
        if q not in {'who','what'} or not frame or frame['pattern'] and not bound:return None
    if q=='what' and low[1:3]==['happens','as'] and not g.w.chronological:
        trial=g.w.fork();gg=type(g)(trial);trial.descriptive_scope=True
        condition,occ=compose(gg,words[3:],text,query=True) or gg.clause(words[3:],text,True)
        if occ or set(trial.entities)!=set(g.w.entities):raise Gap('generic_temporal_question_scope')
        g.w.interpretation_refs.extend(trial.interpretation_refs)
        return Form('generic',(Form('while',(qualified(Var('answer','meaning')),qualified(condition))),)),False
    if q=='what' and low[1] in {'is','are'}:
        named = named_situation_question(g, low[2:])
        if named is not None:
            return named,False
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
        if base and base[0].lower() in finite:options.append([ANSWER,words[1]]+base)
        for i in range(1,len(base)):
            if base[i].lower() in finite:options.append(base[:i]+[words[1]]+base[i:]+[ANSWER])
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
            if base and base[0].lower() in g.w.forms:options.append([ANSWER]+base)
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
            from .reasoning import free_vars
            if facet in {'who','what'} and not any(v.name=='answer' for v in free_vars(n)):continue
            if q in {'who','what'} and (past or occ):mode='occurrence'
            else:mode='occurrence' if past or occ else 'assertion' if q in {'why','how'} and aux in {'is','are','am','was','were'} else None
            if isinstance(n,Atom) and n.predicate=='happen' and isinstance(dict(n.roles).get('subject'),Ref) and dict(n.roles)['subject'].sort=='kind':mode='generic'
            signed=n.args[0] if isinstance(n,Form) and n.op=='not' else n
            owner=subject(signed)
            current=facet in {'why','how'} and aux in {'is','are','am'} and isinstance(owner,Ref) and owner.sort!='kind'
            candidate=selection(n,facet,mode=mode,current=current)
            successes.append((candidate,trial))
            if opt in options:exact.append((candidate,trial))
        except Gap:continue
    if exact:successes=exact
    if not successes:raise Gap('wh_meaning_unresolved')
    if len({semantic_key(n) for n,_ in successes})!=1:raise Gap('wh_meaning_ambiguous')
    n,trial=successes[0];g.w.interpretation_refs.extend(trial.interpretation_refs)
    return n,False
