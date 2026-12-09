"""Bounded, goal-directed acquisition from caller-approved prose documents.

Retrieval proposes units, never meanings. Only native, positive conceptual
classifications are admitted. No source can answer a situated observation.
"""
import hashlib
import re
from .model import Atom, Form, Ref, Var, Number, decode, encode
from .world import Gap
from .relational import kind_evidence
from .reading import split_units


def category_claims(world, text, subject):
    from .language import Grounder
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('category_definition_requires_one_unit')
    view=world.fork();view.chronological=False;view.speaker=view.addressee=None
    view.decoding_observer=None
    node,occ=Grounder(view).decode(text)
    if occ or view.entities!=world.entities or view.claims!=world.claims or view.history!=world.history:
        raise Gap('external_nonconceptual_source')
    def visit(n,positive=True):
        if isinstance(n,Atom):
            r=dict(n.roles)
            if n.predicate=='qualified' and set(r)=={'content','occurrence'} and r['occurrence'] is False:
                yield from visit(r['content'],positive)
            elif n.predicate=='isa' and set(r)=={'subject','kind'} and r['subject']==subject and isinstance(r['kind'],Ref) and r['kind'].sort=='kind':
                yield positive,n
        elif isinstance(n,Form):
            if positive and n.op in {'and','contrast'}:
                for child in n.args:yield from visit(child)
            elif n.op=='not' and len(n.args)==1 and isinstance(n.args[0],Atom) and n.args[0].predicate=='isa':
                yield from visit(n.args[0],False)
    return [(positive,claim,claim!=node) for positive,claim in visit(node)]


def grounded(world,parent):
    return parent.name in world.seed['kinds'] or any(r.name in world.seed['kinds'] for r in world.type_paths(parent))


def validate(world,subject,parent,requirements):
    if not grounded(world,parent):raise Gap('category_prerequisite_unknown')
    if subject==parent or subject.name in world.ancestors(parent.name):raise Gap('classification_cycle')
    if kind_evidence(world,subject,parent.name,world.step)[0] is False:raise Gap('category_contract_conflict')
    if any(kind_evidence(world,parent,r['expected'],world.step)[0] is not True for r in requirements):
        raise Gap('category_requirement_not_proven')


def document_units(documents):
    if not isinstance(documents,list) or len(documents)>64:raise Gap('document_budget')
    units=[];seen=set();size=0
    for doc in documents:
        if not isinstance(doc,dict) or set(doc)!={'id','text'} or not isinstance(doc['id'],str) or not 0<len(doc['id'])<=2048 or doc['id'] in seen or not isinstance(doc['text'],str):
            raise Gap('invalid_document')
        seen.add(doc['id']);size+=len(doc['text'])
        if size>262144:raise Gap('document_size_budget')
        sha=hashlib.sha256(doc['text'].encode()).hexdigest()
        for i,unit in enumerate(split_units(doc['text']),1):
            if len(unit)>4096:raise Gap('input_size')
            units.append((unit,{'document':doc['id'],'sha256':sha,'unit':i}))
            if len(units)>2048:raise Gap('document_unit_budget')
    return units


def acquire(engine,documents,*,max_rounds=8,max_candidates=64,document_targets=()):
    if not engine._current():raise Gap('stale_session_reopen')
    if engine.cursor<len(engine.records):raise Gap('replay_pending')
    if type(max_rounds) is not int or not 0<=max_rounds<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:
        raise Gap('invalid_acquisition_budget')
    units=document_units(documents)
    attempts=[];committed=[];remaining=max_candidates;blocked=set();rounds_used=0
    def plan(subject,requirements,world,rows,stack,question):
        nonlocal remaining
        if subject in stack:raise Gap('classification_cycle')
        if len(stack)>=8:raise Gap('dependency_depth_budget')
        # This is only retrieval. Exact semantic subject ownership and scope
        # are checked by the native decoder, never by substring matching.
        pattern=re.compile(r'(?<!\w)'+re.escape(subject.name)+r'(?!\w)',re.I)
        candidates=[];negative=[]
        for text,source in units:
            if not pattern.search(text):continue
            if remaining<=0:raise Gap('candidate_budget')
            remaining-=1
            try:claims=category_claims(world,text,subject)
            except Gap as exc:
                attempts.append({'subject':subject.name,'source':source,'result':str(exc)});continue
            attempts.append({'subject':subject.name,'source':source,'result':'candidate' if claims else 'no_asserted_classification'})
            for positive,node,projected in claims:
                parent=dict(node.roles)['kind']
                if positive:candidates.append((parent,text,source,projected))
                else:negative.append(parent)
        if not candidates:
            attempts.append({'subject':subject.name,'result':'no_grounded_source_candidate'})
            raise Gap('no_grounded_source_candidate')
        parents={c[0] for c in candidates}
        # Conservative: competing categories need context, not a first-hit win.
        if len(parents)!=1 or negative:raise Gap('competing_source_meanings')
        parent,text,source,projected=min(candidates,key=lambda c:(c[3],c[2]['document'],c[2]['unit']))
        if not grounded(world,parent):plan(parent,[],world,rows,stack|{subject},question)
        validate(world,subject,parent,requirements)
        index=len(engine.records)+len(rows)+1
        if index>engine.MAX_UNITS:raise Gap('step_budget')
        row={'id':f'u{index}r1','revision':1,'active':True,'kind':'external_category','text':text,'speaker':None,'addressee':None,
             'subject':encode(subject),'parent':parent.name,'external_source':source,'projected':projected,'learning_question':question,'requirements':requirements}
        engine._process(world,row)
        if kind_evidence(world,subject,parent.name,world.step)[0] is not True:raise Gap('external_admission_unverified')
        rows.append(row)
    for _ in range(max_rounds):
        queue=engine.clarifications(limit=engine.MAX_UNITS)
        targets=[q for q in queue if q['kind']=='category' and q['id'] not in blocked]
        targets.extend(q for q in document_targets if q['id'] not in blocked and not grounded(engine.w,decode(q['subject'])))
        if not targets or not remaining:break
        rounds_used+=1
        target=min(targets,key=lambda q:(-len(q['targets']),-len(q['requirements']),q['id']))
        rows=[];trial=engine.w.fork()
        try:plan(decode(target['subject']),target['requirements'],trial,rows,set(),target['question'])
        except Gap as exc:
            attempts.append({'target':target['id'],'question':target['question'],'result':str(exc)});blocked.add(target['id']);continue
        # Atomic append of a verified dependency chain; no speculative evidence
        # is published, and reconstruction uses the same native source decoder.
        engine._append('append',rows);engine.resume()
        committed.extend({'step':len(engine.records)-len(rows)+i+1,'subject':r['subject'],'parent':r['parent'],
                          'source':r['external_source'],'projected':r['projected'],'text':r['text']} for i,r in enumerate(rows))
        blocked.clear()
    queue=engine.clarifications(limit=engine.MAX_UNITS)
    return {'committed':committed,'attempts':attempts,'remaining_candidates':remaining,'rounds_used':rounds_used,'open_questions':queue,
            'status':'open' if queue else 'no_detected_gap','certifies_truth':False,'authorizes_action':False}


def _source_context(world):
    """Source-local projection: preserve conceptual evidence, not episode context."""
    view=world.fork();view.chronological=False;view.speaker=view.addressee=view.focus=None
    view.discourse_participants=();view.discourse_focus=None;view.discourse_input='';view.discourse_step=-1
    view.entities={};view.history={};view.events=[];view.decoding_observer=None
    view.holes={};view.bound_refs={};view.interpretation_refs=[]
    for field in ('meaning_focus','conditional_participants','semantic_antecedents','discourse_mode'):
        view.__dict__.pop(field,None)
    view.instructional_scope=True
    return view


def _description_unit(view,text,words=None):
    from .language import Grounder,unresolved
    from .grounding import atoms
    from .reasoning import free_vars
    before=view.claims.copy();g=Grounder(view)
    try:node,occ=g.decode_words(words,text) if words is not None else g.decode(text)
    except Gap as exc:
        # An unresolved imperative candidate with a separately grounded
        # possessive operand can initiate retrieval without asserting a verb.
        words=g.tokens(text);low=[w.casefold() for w in words]
        from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
        if len(low)>2 and low[1]=='your' and low[0].isalpha() and low[0] not in (ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|set(view.forms)|set(view.seed['kinds'])|set(view.seed['properties'])):
            try:
                operand=g.np(words[1:],text,as_kind=True,concept=True,allow_new=False)
                if isinstance(operand,Atom) and operand.predicate=='possessed' and isinstance(dict(operand.roles)['subject'],Ref) and grounded(view,dict(operand.roles)['subject']):
                    exc.detail={**exc.detail,'action_hint':low[0]}
            except Gap:pass
        raise
    if occ or view.entities or view.events or view.history or view.claims!=before or free_vars(node):
        raise Gap('external_description_unresolved_or_situated')
    if unresolved(node):
        raise Gap('external_description_unresolved_or_situated',{'meaning':encode(node),'fragments':[encode(a) for a in atoms(node) if a.predicate.startswith('unresolved_')]})
    return node


def _description_contract(world,node,*,informative=True):
    from .grounding import constraints,atoms
    from .relational import description_report
    from .transitions import role_types,state_value
    def safe(n,domains,scoped=False):
        if isinstance(n,Ref):return n.sort=='kind' and grounded(world,n)
        if isinstance(n,Var):return n in domains
        if isinstance(n,Atom):
            r=dict(n.roles);p=n.predicate
            if p=='qualified':return set(r)=={'content','occurrence'} and r['occurrence'] is False and safe(r['content'],domains,scoped)
            if p=='isa':return all(isinstance(v,Ref) and v.sort=='kind' for v in r.values()) and set(r)=={'subject','kind'} and kind_evidence(world,r['subject'],r['kind'].name,world.step)[0] is True
            if p in {'function','prerequisite'}:
                content='content' if p=='function' else 'object'
                return set(r)=={'subject',content} and safe(r['subject'],domains) and safe(r[content],domains,True)
            if p=='possessed':return scoped and set(r)=={'owner','subject'} and r['owner']==Ref('person','kind') and safe(r['subject'],domains,True)
            if p=='state':
                if not scoped or set(r)!={'subject','dimension','value'} or not safe(r['subject'],domains,True) or not safe(r['value'],domains,True):return False
                state_value(world.seed,r['dimension'],r['value']);return True
            spec=world.seed['frames'].get(p)
            if not scoped or not spec:return False
            for role,value in r.items():
                if role in spec.get('constant_roles',{}):continue
                if not safe(value,domains,True):return False
                expected=role_types(spec).get(role)
                typed=domains.get(value,value)
                if isinstance(typed,Atom) and typed.predicate=='possessed':typed=dict(typed.roles)['subject']
                if expected and kind_evidence(world,typed,expected,world.step)[0] is not True:return False
            return True
        if isinstance(n,Form):
            if n.op in {'exists','forall'}:
                return scoped and isinstance(n.domain,Ref) and safe(n.domain,domains) and safe(n.args[0],{**domains,n.var:n.domain},True)
            if n.op in {'if','purpose','means','capable','request'}:return all(safe(a,domains,True) for a in n.args)
            if n.op=='and' or scoped and n.op in {'or','before'}:return all(safe(a,domains,scoped) for a in n.args)
            if n.op=='not':return scoped and isinstance(n.args[0],Atom) and n.args[0].predicate=='state' and safe(n.args[0],domains,True)
            return False
        return isinstance(n,(str,bool,Number))
    if not safe(node,{}):
        detail={'meaning':encode(node)}
        # Only a structurally resolved generic directive may initiate category
        # acquisition. Do not mine guesses from ambiguous/unparsed fragments.
        if isinstance(node,Form) and (node.op=='request' or node.op=='if' and isinstance(node.args[1],Form) and node.args[1].op=='request'):
            from .concepts import references
            dependencies={r:[] for r in references(node) if not grounded(world,r)}
            for a in atoms(node):
                roles=dict(a.roles)
                for role,expected in role_types(world.seed['frames'].get(a.predicate,{'roles':{}})).items():
                    v=roles.get(role)
                    if isinstance(v,Atom) and v.predicate=='possessed':v=dict(v.roles)['subject']
                    if v in dependencies and expected in world.seed['kinds']:
                        req={'role':role,'expected':expected}
                        if req not in dependencies[v]:dependencies[v].append(req)
            detail['dependencies']=[{'subject':encode(r),'requirements':req} for r,req in sorted(dependencies.items(),key=lambda x:x[0].name)]
        raise Gap('external_description_scope_or_grounding',detail)
    if not constraints(world,node) or description_report(world,node)[0] is not True:raise Gap('external_description_contract')
    # An already learned classification is not a new description.
    def has_description(n):
        if isinstance(n,Atom):
            if n.predicate=='qualified':return has_description(dict(n.roles)['content'])
            return n.predicate in {'function','prerequisite'}
        return isinstance(n,Form) and (n.op in {'if','purpose','means','capable','request'} or n.op=='and' and any(has_description(x) for x in n.args))
    if informative and not has_description(node):raise Gap('no_new_description')
    return node



def description_claim(world,text,context=(),*,informative=True):
    """Re-decode contiguous source evidence with a local native context.

    Context is raw evidence, not a trusted meaning or a customer identity.
    Only the final validated description is portable. Prefixes are never
    imported as situated observations or executed as actions.
    """
    from .language import Grounder
    from .composition import instructional_participants,ordered_request,participant_kinds
    if not isinstance(text,str) or not isinstance(context,(tuple,list)) or len(context)>8 or any(not isinstance(u,str) for u in context) or sum(map(len,context))+len(text)>16384:
        raise Gap('source_context_budget')
    view=_source_context(world);prior=None
    for unit in (*context,text):
        if not isinstance(unit,str) or len(unit)>4096 or len(split_units(unit))!=1:raise Gap('description_requires_one_unit')
        words=Grounder(view).tokens(unit);continuation=bool(words and words[0].lower()=='then')
        local=instructional_participants(view,prior) if prior is not None else set()
        if not local and prior is not None:local=participant_kinds(view,prior)
        view.conditional_participants=tuple(sorted(local,key=repr))
        if continuation and prior is None:raise Gap('source_sequence_anchor_missing')
        node=_description_unit(view,unit,words[1:] if continuation else None)
        if continuation:
            # A sentence boundary may end a leading conditional's scope.
            if isinstance(prior,Form) and prior.op=='if':raise Gap('source_sequence_condition_scope_unresolved')
            node=ordered_request((prior,node))
        _description_contract(world,node,informative=False)
        prior=node
        view.remember_discourse(node)
    return _description_contract(world,prior,informative=informative)

def open_action_source(world,text):
    """Decode an independent, descriptive open action or explicit consequence.

    Keep the original action handle and local role bindings. No prior discourse,
    situated participants, unknown subordinate scopes, or lexical lesson may
    supply missing roles. This is a source candidate, not an assertion.
    """
    from .language import Grounder
    from .concepts import action_rule_parts
    from .reasoning import free_vars
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('description_requires_one_unit')
    view=world.fork();view.chronological=False;view.speaker=view.addressee=view.focus=None
    view.discourse_participants=();view.discourse_focus=None;view.discourse_input='';view.discourse_step=-1
    view.entities={};view.history={};view.events=[];view.decoding_observer=None
    view.interpretation_refs=[];view.instructional_scope=True
    node,occ=Grounder(view).decode(text)
    if occ or view.entities or view.events or view.history or view.claims!=world.claims or free_vars(node):
        raise Gap('external_action_model_scope')
    if action_rule_parts(node) is None:
        if not isinstance(node,Atom) or node.predicate!='unresolved_action':raise Gap('external_action_model_scope')
        roles=dict(node.roles);surface=roles.pop('surface',None)
        if not isinstance(surface,str) or not surface or set(roles) not in ({'subject'},{'subject','object'}) or any(not isinstance(v,Ref) or v.sort!='kind' for v in roles.values()) or len(set(roles.values()))!=len(roles):raise Gap('external_action_model_scope')
    return node,tuple(view.interpretation_refs)


def action_model_claim(world,text):
    """Decode a generic consequence; require independently grounded roles."""
    from .concepts import action_rule_parts, references
    node,refs=open_action_source(world,text)
    parts=action_rule_parts(node)
    if parts is None:raise Gap('external_action_model_scope')
    guard,result=parts
    missing={r for r in references(guard) if not grounded(world,r)}
    if missing:
        raise Gap('external_action_model_ungrounded_participant',{'meaning':encode(node),'dependencies':[{'subject':encode(r),'requirements':[]} for r in sorted(missing,key=lambda r:r.name)]})
    return node,refs


def retain_action_model(world,text,expected):
    """Use the existing nonasserting source receipt and consequence validator."""
    from .concepts import action_rules,action_rule_parts
    from copy import deepcopy
    parts=action_rule_parts(expected)
    if parts is None:raise Gap('external_action_model_scope')
    guard,result=parts;roles=dict(guard.roles);surface=roles.pop('surface')
    view=world
    # A later lexical lesson may close this previously open source. Recheck
    # the raw open meaning with only that learned form masked, then require
    # the fully grounded interpretation to preserve its roles and result.
    if surface in world.forms and surface in world.learned_forms:
        view=world.fork();view.seed=deepcopy(world.seed)
        frame=view.forms.pop(surface)
        view.seed['frames'][frame]['forms'].remove(surface)
        if surface in view.seed['completed_forms']:view.seed['completed_forms'].remove(surface)
        view.seed.get('action_role_domains',{}).pop(surface,None)
        view.learned_forms.pop(surface,None)
    node,refs=action_model_claim(view,text)
    if node!=expected:raise Gap('external_action_model_changed')
    world.interpretation_refs.extend(refs)
    if view is not world:
        try:resolved=description_claim(world,text)
        except Gap:resolved=None
        if isinstance(resolved,Form) and resolved.op=='if' and resolved.args[1]==result:
            candidate=resolved.args[0]
            if isinstance(candidate,Atom) and candidate.predicate==frame and dict(candidate.roles)==roles:
                fields=('discourse_participants','discourse_focus','discourse_input','discourse_step','focus')
                prior={name:getattr(world,name) for name in fields}
                world.interpretation_refs.append(world.learned_forms[surface])
                world.admit(resolved,text);world.__dict__.update(prior)
                return
    world.keep_fragment(node,text,set(world.entities))
    models=[m for m in action_rules(world) if world.traces[m['id']].input_id==world.input_id]
    if len(models)!=1:raise Gap('external_action_model_not_revalidated')
    return models[0]


def _ready(engine):
    if not engine._current():raise Gap('stale_session_reopen')
    if engine.cursor<len(engine.records):raise Gap('replay_pending')


def _portable_record(row):
    keys=('kind','text','external_source','projected','subject','parent','meaning','context')
    return {k:row[k] for k in keys if k in row}


def _identity(row):
    from .grounding import digest
    return digest(row)


def _row(engine,portable,index):
    # Transfer raw approved evidence, not trace IDs, customer data or proof claims.
    kind=portable.get('kind')
    fields={'kind','text','external_source','projected'}|({'subject','parent'} if kind=='external_category' else {'meaning'})
    if kind=='external_description' and 'context' in portable:fields.add('context')
    if kind not in {'external_category','external_description','external_action_model'} or set(portable)!=fields:raise Gap('invalid_shared_evidence')
    source=portable['external_source'];text=portable['text']
    if not isinstance(text,str) or not 0<len(text)<=4096 or not isinstance(source,dict) or set(source)!={'document','sha256','unit'} or not isinstance(source['document'],str) or not 0<len(source['document'])<=2048 or not isinstance(source['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',source['sha256']) or type(source['unit']) is not int or not 1<=source['unit']<=2048 or type(portable['projected']) is not bool:raise Gap('invalid_shared_evidence')
    if 'context' in portable:
        context=portable['context']
        if not isinstance(context,list) or not 0<len(context)<=8 or len(context)>=source['unit'] or any(not isinstance(u,str) or not 0<len(u)<=4096 or len(split_units(u))!=1 for u in context) or sum(map(len,context))+len(text)>16384:
            raise Gap('invalid_source_context')
    if kind=='external_category':
        subject=portable['subject']
        if not isinstance(subject,dict) or set(subject)!={'type','name','sort'} or subject['type']!='Ref' or subject['sort']!='kind' or not isinstance(subject['name'],str) or not 0<len(subject['name'])<=128 or not isinstance(portable['parent'],str) or not 0<len(portable['parent'])<=128:raise Gap('invalid_shared_category')
    elif portable['projected']:raise Gap('invalid_shared_description')
    if index>engine.MAX_UNITS:raise Gap('step_budget')
    return {**portable,'id':f'u{index}r1','revision':1,'active':True,'speaker':None,'addressee':None,'requirements':[],'learning_question':'approved shared source'}


def _checked_process(engine,world,row):
    before=len(world.gaps)
    try:engine._process(world,row)
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as exc:raise Gap('external_evidence_not_revalidated') from exc
    if row['kind']=='external_action_model':
        from .concepts import action_rules
        # Retention deliberately produces a gap, not an assertion. Require a
        # validated receipt belonging to this input, not a historical match.
        if len(world.gaps)>before and any(world.traces[m['id']].input_id==row['id'] for m in action_rules(world)):return
        if len(world.gaps)==before and any(world.traces[t].input_id==row['id'] for t in world.claims):return
        raise Gap('external_evidence_not_revalidated')
    if len(world.gaps)!=before or not any(world.traces[t].input_id==row['id'] for t in world.claims):
        raise Gap('external_evidence_not_revalidated')


def _action_definition(text):
    """Recognize an explicit declaration; the native compiler owns its meaning.

    The bounded RHS may compose existing operators. Merely recognizing it is
    not evidence that the composition is understood or may execute effects.
    """
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    # An explicitly introduced generic argument is a parameter, not an
    # indefinite witness or a category restriction. The RHS must refer to
    # that parameter; the typed compiler below the source boundary validates
    # the complete expression. Unsupported templates remain pending.
    parameterized=re.fullmatch(r'\s*(?:to )?([a-z]+(?: [a-z]+){0,2}?) (that something|something) means to ([a-z0-9 ()\'-]+?)\s*[.!]?\s*',text.casefold())
    if parameterized:
        surface,argument,known=parameterized.groups();known=known.strip();rhs=known.split()
        reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never','always','can','must','may'}
        forbidden={'never','and','or','if','unless','then','until'}
        if (surface.split()[0] not in reserved and not set(surface.split()) & (forbidden|{'not'})
                and 1<=len(rhs)<=48 and 'it' in re.findall(r'[a-z]+',known)):
            return surface,known,argument
        return None
    match=re.fullmatch(r'\s*(?:to )?([a-z]+(?: [a-z]+){0,2}) means to ([a-z]+(?: [a-z]+){0,2}?)(?: (a|an) ([a-z]+(?: [a-z]+){0,2}))?\s*[.!]?\s*',text.casefold())
    if not match:
        # More complex controller-only compositions use the same native
        # compiler. Plain frame aliases retain the established branch below.
        generic=re.fullmatch(r'\s*(?:to )?([a-z]+(?: [a-z]+){0,2}) means to ([a-z0-9 ()\'-]+?)\s*[.!]?\s*',text.casefold())
        if generic is None:return None
        surface,known=generic.groups();known=known.strip()
        reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never','always','can','must','may'}
        if (surface.split()[0] in reserved or set(surface.split())&{'not','never','and','or','if','unless','then','until'}
                or not 1<=len(known.split())<=48 or surface==known):return None
        return surface,known,None
    surface,known,article,obj=match.groups()
    reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never','always','can','must','may'}
    # The explicit RHS may contain a signed state complement. The native
    # compiler, not this surface recognizer, validates its state operation.
    # No scope/negation is accepted on the declared surface itself.
    rhs=known.split();signed=len(rhs)==3 and rhs[1]=='not' and not obj
    forbidden={'not','never','and','or','if','unless','then','until'}
    if (surface==known or surface.split()[0] in reserved
            or set(surface.split()) & forbidden):return None
    if known.split()[0] in reserved:
        # Native unary operators and copular state descriptions are valid
        # bodies, not lexical targets. Other reserved forms remain rejected.
        if not obj and rhs[0] in {'not','can','must','may','be'}:
            return surface,known,None
        return None
    if obj and ' ' in surface:return None # do not generalize scoped phrase morphology
    return surface,known,article+' '+obj if obj else None


def _negative_action_definition(text):
    # Negated equivalence is counterevidence, never a positive lexical lesson.
    normalized,n=re.subn(r'\b(?:does not|doesn\'t) mean to\b','means to',text,count=1,flags=re.I)
    return _action_definition(normalized) if n else None


def _property_definition(text):
    """An explicit bounded property equivalence, resolved by the native table."""
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    match=re.fullmatch(r'\s*([a-z]+(?:-[a-z]+)*) means ([a-z]+(?:-[a-z]+)*)\s*[.!]?\s*',text.casefold())
    if not match:return None
    surface,known=match.groups()
    reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never','always','can','must','may'}
    if surface==known or surface in reserved or known in reserved:return None
    return surface,known,None


def _negative_property_definition(text):
    normalized,n=re.subn(r'\b(?:does not|doesn\'t) mean\b','means',text,count=1,flags=re.I)
    return _property_definition(normalized) if n else None


def _reading_definition(text):
    for kind,positive,negative in (('action',_action_definition,_negative_action_definition),
                                   ('property',_property_definition,_negative_property_definition)):
        pair=positive(text)
        if pair:return kind,pair,True
        pair=negative(text)
        if pair:return kind,pair,False
    return None


def reading_definition_scope(world,source=None):
    """Return an exact current native context owner, never a topic name."""
    roots=getattr(world,'active_roots',{})
    if source is None:
        context=getattr(world,'active_open_context',None)
        if not context:return None
        anchor=context['source'];origin=roots.get(anchor)
        if not origin or origin['trace']!=context['trace']:return None
        from .situations import context_owner_root
        if 'owner_root' in context and context_owner_root(origin)!=context['owner_root']:return None
    else:
        record=roots.get(source)
        if not record:return None
        from .situations import current_context_requirement
        if not current_context_requirement(world,record.get('context_requirement')):return None
        node=record['root']
        if not isinstance(node,Atom) or node.predicate!='unresolved_fragment':return None
        fields=dict(node.roles)
        if fields.get('reason')!='descriptive_context_open':return None
        anchor=fields.get('context_source',source);origin=roots.get(anchor)
        if not origin:return None
    trace=world.traces.get(origin['trace'])
    if trace is None or trace.input_id!=anchor:return None
    from .situations import context_owner_root
    return anchor,context_owner_root(origin)


def process_reading_lexicon(world,record):
    """Decode with a context lexicon only after this unit's owner is known.

    The first ordinary decode supplies ownership. A later bounded replay can
    use its exact overlay; a new context opener cannot borrow its predecessor.
    An opener first repeats its ordinary decode, then keeps that original
    native owner separate from any lexical refinement of its body.
    A mismatched re-decode is discarded and retried with the ordinary lexicon.
    """
    from .session import Engine
    source=record['id'];expected=getattr(world,'reading_lexical_owners',{}).get(source)
    overlay=getattr(world,'reading_context_lexicons',{}).get(expected)
    opener=expected is not None and expected[0]==source
    eligible=overlay is not None and (opener or reading_definition_scope(world)==expected)
    if not eligible:
        Engine._process(world,record);return 0,0,0
    before=world.fork()
    if opener:
        Engine._process(before,record)
        if reading_definition_scope(before,source)!=expected:
            world.__dict__.clear();world.__dict__.update(before.__dict__)
            from .reading_replay_dependencies import pause_dependencies
            with pause_dependencies(world):
                world.reading_scoped_checks={**getattr(world,'reading_scoped_checks',{}),
                                             source:{'basis':overlay['basis'],'rejected':True}}
            return 1,1,1
    fields=('seed','forms','learned_forms','learned_frames','learned_kinds','learned_modifiers','reading_action_declarations','property_lessons')
    original={field:getattr(world,field,{}) for field in fields}
    if opener:world.reading_context_opener=expected
    for field in fields:setattr(world,field,overlay[field] if field in {'seed','reading_action_declarations'} else dict(overlay[field]))
    try:
        Engine._process(world,record)
        rejected=reading_definition_scope(world,source)!=expected
    finally:
        for field,value in original.items():setattr(world,field,value)
        if opener:world.__dict__.pop('reading_context_opener',None)
    if rejected:
        world.__dict__.clear();world.__dict__.update(before.__dict__)
        if not opener:Engine._process(world,record)
    # Rejection is a completed owned check, not permission to retry forever.
    from .reading_replay_dependencies import pause_dependencies
    with pause_dependencies(world):
        world.reading_scoped_checks={**getattr(world,'reading_scoped_checks',{}),
                                     source:{'basis':overlay['basis'],'rejected':rejected}}
    return 1,int(rejected),int(opener)


def retain_reading_definition(world,text,source):
    """Own an explicit declaration without decoding it as an ordinary act.

    Recognition alone does not license a collection-wide alias. The actual
    reading context, including an inherited unresolved scope, belongs to the
    declaration's receipt and is checked by the collection lexical view.
    """
    if getattr(world,'language_adapter','en')!='en':return False
    declaration=_reading_definition(text)
    if declaration is None:return False
    kind,pair,positive=declaration
    from copy import deepcopy
    world.step+=1;world.input_id=source;world.holes.clear();world.interpretation_refs.clear()
    context=deepcopy(getattr(world,'active_open_context',None))
    if context:
        scope=reading_definition_scope(world)
        context['root']=scope[1] if scope else None
    dependencies=(context['trace'],) if context and context.get('trace') in world.traces else ()
    trace=world.trace(text,'reading_'+kind+'_definition',dependencies)
    owner={'source':source,'text':text,'pair':pair,
           'positive':positive,'context':context,'trace':trace,
           **({'definition_kind':kind} if kind!='action' else {})}
    from .reading_replay_dependencies import pause_dependencies
    with pause_dependencies(world):
        world.reading_definition_owners={**getattr(world,'reading_definition_owners',{}),source:owner}
    world.gaps.append({'step':world.step,'input':source,'text':text,
                      'reason':'explicit_'+kind+'_definition','detail':deepcopy(owner)})
    return True


def reading_definition_evidence(world,gap,at=None):
    """Explain an accepted lexical declaration without erasing its source.

    A retained declaration marker records ownership and recognition. It is
    unresolved only while its exact live declaration lacks an accepted native
    binding. Names or a successful unrelated alias cannot settle that marker.
    """
    if (gap.get('reason') not in {'explicit_action_definition','explicit_property_definition'}
            or not getattr(world,'active_reading',False)):
        return None
    at=world.step if at is None else at
    owners=getattr(world,'reading_definition_owners',{})
    definitions=getattr(world,'reading_definitions',{})
    reviewed={**getattr(world,'reading_reviewed_knowledge',{}),
              **getattr(world,'reading_reviewed_properties',{})}
    from .situations import current_context_requirement
    def current_owner(source):
        owner=owners.get(source)
        if not owner or owner.get('attribution_valid') is False or not owner.get('positive'):
            return None
        trace=world.traces.get(owner.get('trace'))
        kind=owner.get('definition_kind','action')
        if (trace is None or trace.step>at or trace.input_id!=source
                or trace.rule!='reading_'+kind+'_definition' or trace.text!=owner.get('text')):
            return None
        context=owner.get('context')
        if context and (context.get('root') is None or not current_context_requirement(world,context)):
            return None
        return owner
    owner=current_owner(gap.get('input'))
    if (owner is None or owner.get('trace')!=gap.get('detail',{}).get('trace')
            or owner.get('text')!=gap.get('text')
            or gap['reason']!='explicit_'+owner.get('definition_kind','action')+'_definition'):
        return None
    def sources(record):
        expected=record.get('owner',{}).get('context')
        for source in record.get('equivalent_sources',[record.get('source')]):
            live=current_owner(source)
            if live is None:continue
            context=live.get('context')
            actual=({'source':context['source'],'root':encode(context['root'])}
                    if context else None)
            if actual==expected:yield live
    memo={}
    def evidence(identifier,stack=()):
        if identifier in memo:return memo[identifier]
        if identifier in stack or len(stack)>64:return None
        record=definitions.get(identifier) or reviewed.get(identifier)
        if record is None:return None
        traces=set();identifiers={identifier}
        if identifier in definitions:
            live=next(sources(record),None)
            if live is None or not record.get('owner',{}).get('decoded'):return None
            application=record.get('application_context')
            if application and not current_context_requirement(world,
                    {'source':application['source'],'root':decode(application['root'])}):return None
            traces.add(live['trace'])
        dependencies=(*record.get('schema_dependencies',()),
                      *record.get('expression',{}).get('dependencies',()),
                      *((record['depends_on'],) if record.get('depends_on') else ()))
        for dependency in dependencies:
            nested=evidence(dependency,(*stack,identifier))
            if nested is None:return None
            identifiers.update(nested[0]);traces.update(nested[1])
        memo[identifier]=(identifiers,traces)
        return memo[identifier]
    for identifier,record in definitions.items():
        if (gap['input'] not in record.get('equivalent_sources',[record.get('source')])
                or record.get('definition_kind','action')!=owner.get('definition_kind','action')
                or record.get('surface')!=owner.get('pair',(None,))[0]):continue
        resolved=evidence(identifier)
        if resolved is not None:
            return {'definition_ids':sorted(resolved[0]),
                    'source_traces':sorted(resolved[1]|{owner['trace']})}
    return None


def _definition_record(portable,*,kind='action',negative=False):
    if not isinstance(portable,dict) or set(portable)!={'text','external_source'}:raise Gap('invalid_shared_action_definition')
    text,source=portable['text'],portable['external_source']
    if not isinstance(text,str) or not 0<len(text)<=4096 or not isinstance(source,dict) or set(source)!={'document','sha256','unit'} or not isinstance(source['document'],str) or not 0<len(source['document'])<=2048 or not isinstance(source['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',source['sha256']) or type(source['unit']) is not int or not 1<=source['unit']<=2048:raise Gap('invalid_shared_action_definition')
    pair=(_negative_property_definition(text) if negative else _property_definition(text)) if kind=='property' else _action_definition(text)
    if pair is None:raise Gap('explicit_action_definition_required')
    surface,known,obj=pair
    if kind=='property':
        return {**portable,'surface':surface,'known':known,'definition_kind':'property','positive':not negative,
                'id':'property_lesson:external:'+_identity(portable)}
    return {**portable,**({'definition_object':obj} if obj else {}),'surface':surface,'known':known,'infinitive':True,'id':'lesson:external:'+_identity(portable)}


def _portable_definition(row):return {k:row[k] for k in ('text','external_source')}


def _shadow_source_action_bindings(seed,declarations,*,denied=()):
    """Reserve explicitly owned surface families in a disposable lexicon.

    Native frame contracts remain available. Only their colliding language
    bindings are hidden, so the ordinary strict definition closure can install
    a source-owned meaning. Conflicting or pending declarations cannot silently
    reuse the old sense. The caller never applies this mask to the live seed.
    """
    from .acquisition import regular_forms
    surfaces={surface for surface,rows in (declarations or {}).items()
              if any(row['positive'] for row in rows)
              and surface not in seed['kinds'] and surface not in seed['properties']}
    surfaces.update(denied)
    forms={form for surface in surfaces if ' ' not in surface
           for form,_ in regular_forms(surface)}
    for spec in seed['frames'].values():spec['forms']=[form for form in spec['forms'] if form not in forms]
    for field in ('completed_forms','imperative_aliases'):
        if field in seed:seed[field]=[form for form in seed[field] if form not in forms]
    for field in ('action_role_domains','surface_alternatives','predicate_expressions',*seed.get('learnable_lexical_tables',())):
        for form in forms:seed.get(field,{}).pop(form,None)
    for spec in seed.get('complement_operators',{}).values():
        spec['forms']=[form for form in spec['forms'] if form not in forms]
    # A whole phrase declaration owns that exact phrase, without generating
    # English inflections for it. Dependent phrase shortcuts must not silently
    # borrow a different native meaning through a newly shadowed target.
    phrases=seed.get('predicate_phrases',{})
    for phrase,target in tuple(phrases.items()):
        if phrase in surfaces or target in forms:del phrases[phrase]


def _source_world(engine,definitions=None,*,strict=False,property_definitions=(),reviewed_properties=(),reviewed_knowledge=None,action_declarations=None):
    """Rebuild a source lexicon using the same journal definition closure.

    Portable acquisition keeps the empty reviewed view. Private reading may
    explicitly supply current reviewed lexical records, never the live World.
    """
    from .session import Engine
    from .world import World
    from .acquisition import definition_entries,reviewed_property_view
    from copy import deepcopy
    if definitions is None:definitions=[_portable_definition(r) for r in engine.definitions.values() if r.get('external_source')]
    if not isinstance(definitions,list) or len(definitions)>64:raise Gap('definition_budget')
    if not isinstance(property_definitions,(list,tuple)) or len(property_definitions)>2048:raise Gap('definition_budget')
    base=engine._native_base_seed()
    if not definitions and not property_definitions and not reviewed_properties and not action_declarations and not any((reviewed_knowledge or {}).values()):return World(seed=base),[],[]
    accepted=[];omitted=[];pending=[_definition_record(p) for p in definitions]
    if len({r['surface'] for r in pending})!=len(pending):raise Gap('conflicting_source_definitions')
    with Engine(seed=base,diagnostics=False,_upgrade_cognition=False) as scratch:
        reviewed=reviewed_property_view(engine.base_seed,reviewed_properties)
        scratch.property_lessons=deepcopy(reviewed)
        reviewed_rows={}
        if reviewed_knowledge is not None:
            fields={'direct_lessons','definitions','nominal_lessons'}
            if not isinstance(reviewed_knowledge,dict) or set(reviewed_knowledge)!=fields:
                raise Gap('invalid_reviewed_lexical_knowledge')
            for field,records in reviewed_knowledge.items():
                if (not isinstance(records,(list,tuple)) or any(not isinstance(row,dict)
                        or not isinstance(row.get('surface'),str) or not isinstance(row.get('id'),str)
                        for row in records) or len({row['surface'] for row in records})!=len(records)):
                    raise Gap('invalid_reviewed_lexical_knowledge')
                setattr(scratch,field,{row['surface']:deepcopy(row) for row in records})
        scratch._rebuild_seed()
        declarations={row['id']:row for row in scratch.definitions.values()}
        for lesson in scratch.lessons.values():
            ident=lesson['id'];declaration=declarations.get(ident)
            if ident not in reviewed_rows:
                reviewed_rows[ident]={**deepcopy(declaration or lesson),
                    'depends_on':lesson.get('depends_on'),'frame':lesson['frame'],'forms':[],
                    'authority':'reviewed_action_definition' if declaration else 'reviewed_action_lesson',
                    'knowledge_scope':'engine_private'}
            reviewed_rows[ident]['forms'].append(lesson['surface'])
        for lesson in scratch.nominal_lessons.values():
            reviewed_rows[lesson['id']]={**deepcopy(lesson),
                'authority':'reviewed_modifier_contract' if 'domain' in lesson else 'reviewed_nominal_definition',
                'knowledge_scope':'engine_private'}
        # Source evidence may use reviewed meaning, but cannot complete a
        # missing reviewed prerequisite and thereby authenticate a pending
        # private lesson. Only the independently reconstructed closure enters
        # the disposable source compiler.
        frozen=deepcopy(scratch.lessons)
        active_reviewed={lesson['id'] for lesson in frozen.values()}
        scratch._reading_reviewed_dependencies=frozenset(active_reviewed)
        # An ordinary declaration owns its local surface. Freeze other
        # reviewed meanings before replacing the colliding form family, so
        # a reviewed dependent is not reinterpreted through the new source.
        shadowed={frozen[row['surface']]['id'] for row in pending if row['surface'] in frozen}
        for surface,records in (action_declarations or {}).items():
            if surface in frozen and any(row['positive'] for row in records):
                # Conflicting or still-open positive source declarations
                # cannot silently fall back to the private word's old sense.
                shadowed.add(frozen[surface]['id'])
        reviewed_overrides={row['surface']:{'id':frozen[row['surface']]['id'],
            'frame':frozen[row['surface']]['frame']} for row in pending if row['surface'] in frozen}
        # A reviewed acquired frame is a stable native contract even when
        # its original lexical alias is locally shadowed.
        for lesson in frozen.values():
            if 'schema' in lesson:scratch.base_seed['frames'][lesson['frame']]=deepcopy(lesson['schema'])
        # Base vocabulary is not an irrevocable choice of sense inside an
        # explicitly owned source. Freeze reviewed meanings first, then hide
        # colliding base aliases only in this disposable compiler. Portable
        # acquisition supplies no owned declarations and retains its strict
        # no-replacement contract.
        _shadow_source_action_bindings(scratch.base_seed,action_declarations)
        pending_properties=sorted({_definition_record(p,kind='property',negative=_negative_property_definition(p['text']) is not None)['surface'] for p in property_definitions})
        source_rows=tuple({**row,'source_owned_expression':True,'expression_pending_properties':pending_properties,
                           **({'source_owned_phrase':True} if ' ' in row['surface'] else {})}
                          if any(d['positive'] for d in (action_declarations or {}).get(row['surface'],()))
                          else row for row in pending)
        source_ids={row['id'] for row in source_rows};blocked=set();denied_base=set()
        while True:
            # A denial's RHS may become grounded only after source aliases
            # close. Rebuild from the frozen reviewed basis after masking a
            # challenged binding, so dependent source aliases lose it too.
            shadowed_forms={surface for surface,lesson in frozen.items() if lesson['id'] in shadowed}
            scratch.direct_lessons={surface:lesson for surface,lesson in frozen.items()
                if lesson['id'] not in shadowed and lesson.get('phrase_target') not in shadowed_forms}
            scratch.definitions={};scratch._rebuild_seed()
            pending=[row for row in source_rows if row['id'] not in blocked]
            accepted=[];omitted=[{'source':row['external_source'],'reason':'denied_source_definition'}
                                for row in source_rows if row['id'] in blocked]
            while pending:
                progress=False
                for row in pending[:]:
                    try:
                        if row['surface'] in scratch.seed['kinds'] or row['surface'] in scratch.seed['properties']:raise Gap('action_definition_collides_with_grounded_concept')
                        entries=definition_entries(scratch.seed,scratch.lessons,row,property_lessons=scratch.property_lessons)
                        if entries is None:continue
                        if not entries:raise Gap('action_definition_already_grounded')
                        scratch._apply('definition',row);accepted.append(_portable_definition(row))
                    except Gap as exc:
                        omitted.append({'source':row['external_source'],'reason':str(exc)})
                    pending.remove(row);progress=True
                if not progress:break
            omitted.extend({'source':row['external_source'],'reason':'definition_target_ungrounded'} for row in pending)
            challenged=set();challenged_base=set()
            bindings={form for spec in scratch.seed['frames'].values() for form in spec['forms']}
            bindings.update(scratch.seed.get('predicate_phrases',{}))
            for surface,records in (action_declarations or {}).items():
                lesson=scratch.lessons.get(surface)
                if lesson is None and surface not in bindings:continue
                for row in records:
                    if row['positive']:continue
                    # Inspect the actual mentioned form, not newly generated
                    # inflections of an already inflected direct lesson.
                    probe={'surface':surface,'known':row['known'],'infinitive':True,'exact':True,
                           'id':lesson['id'] if lesson else row['source'],'text':row['text'],'source_owned_expression':True,'expression_pending_properties':pending_properties,
                           **({'source_owned_phrase':True} if ' ' in surface else {}),
                           **({'definition_object':row['definition_object']} if row['definition_object'] else {})}
                    try:equivalent=definition_entries(scratch.seed,scratch.lessons,probe,property_lessons=scratch.property_lessons)==[]
                    except Gap:equivalent=False
                    if equivalent:
                        if lesson is None:challenged_base.add(surface)
                        else:challenged.add(lesson['id'])
            more_reviewed=(challenged & active_reviewed)-shadowed
            more_source=(challenged & source_ids)-blocked
            more_base=challenged_base-denied_base
            if not more_reviewed and not more_source and not more_base:break
            # Monotone masks also settle a denial whose newly understood
            # target itself depended on the challenged alias; it cannot
            # reauthenticate the same mapping by oscillating between passes.
            shadowed.update(more_reviewed);blocked.update(more_source)
            denied_base.update(more_base)
            # A default surface has no learned-lesson ID. An exact native
            # equivalence denial still owns its local reading, including when
            # the RHS only became understandable during this closure pass.
            # Different or unresolved RHS meanings never establish this mask.
            _shadow_source_action_bindings(scratch.base_seed,None,denied=more_base)
        property_accepted,property_omitted=_source_property_definitions(scratch,property_definitions,reviewed=reviewed)
        accepted.extend(property_accepted);omitted.extend(property_omitted)
        if strict and omitted:raise Gap('external_action_definition_not_revalidated',{'omitted':omitted})
        world=scratch._blank()
        world.reading_reviewed_properties={row['id']:{**deepcopy(row),
            'authority':'reviewed_property_definition','knowledge_scope':'engine_private'} for row in reviewed.values()}
        world.reading_reviewed_knowledge=reviewed_rows
        world.reading_reviewed_action_overrides=reviewed_overrides
        return world,accepted,omitted


def _source_property_definitions(scratch,definitions,*,reviewed=None):
    """Resolve source property declarations using the reviewed binding contract.

    Native signed/typed bindings determine equivalence and denial. Missing
    targets remain pending, and a contradictory dependency cannot license itself.
    All mutation is confined to the disposable source compiler.
    """
    from .acquisition import property_lesson_entry
    from copy import deepcopy
    reviewed=reviewed or {}
    groups={};negative={};blocked=set();hidden_reviewed=set();reasons={};reviewed_denials={}
    for portable in definitions:
        denied=_negative_property_definition(portable['text']) is not None
        row=_definition_record(portable,kind='property',negative=denied)
        (negative if denied else groups).setdefault(row['surface'],[]).append(row)
    def choices_for(surface,rows,properties):
        denials=negative.get(surface,())
        candidates=[row for row in rows if not any(d['known']==row['known'] for d in denials)]
        if any(row['known'] not in properties for row in candidates):return None
        choices={}
        for row in candidates:
            binding=properties[row['known']]
            if any(properties.get(d['known'])==binding for d in denials):continue
            choices.setdefault(_identity(binding),[]).append(row)
        return choices
    foundation={**scratch.base_seed['properties'],**{surface:row['binding'] for surface,row in reviewed.items()}}
    replacements=set()
    for surface,rows in groups.items():
        choices=choices_for(surface,rows,foundation)
        if surface in reviewed and choices and len(choices)==1:
            target=next(iter(choices.values()))[0]['known']
            if foundation[target]!=reviewed[surface]['binding']:replacements.add(surface)
    while True:
        masked=hidden_reviewed|(replacements-blocked)
        scratch.property_lessons={surface:deepcopy(row) for surface,row in reviewed.items() if surface not in masked}
        scratch._rebuild_seed()
        pending={surface:rows for surface,rows in groups.items() if surface not in blocked}
        accepted={};reasons={surface:'denied_source_definition' for surface in blocked};conflicting_reviewed=set()
        while pending:
            progressed=False
            for surface,rows in list(pending.items()):
                choices=choices_for(surface,rows,scratch.seed['properties'])
                if choices is None:continue
                if len(choices)!=1:
                    reasons[surface]='conflicting_source_definitions' if len(choices)>1 else 'denied_source_definition'
                else:
                    members=next(iter(choices.values()))
                    row=min(members,key=lambda r:(r['known'],r['id']))
                    try:
                        prior=reviewed.get(surface)
                        replacement=prior is not None and prior['binding']!=scratch.seed['properties'][row['known']]
                        if replacement and surface in scratch.property_lessons:
                            scratch.property_lessons.pop(surface);scratch._rebuild_seed()
                        forms={form for spec in scratch.seed['frames'].values() for form in spec['forms']}
                        entry=property_lesson_entry(scratch.seed,forms,scratch.property_lessons,surface,row['known'])
                        if entry is None:raise Gap('property_definition_already_grounded')
                        scratch._apply('property_lesson',{**entry,**row,
                            **({'reviewed_prior':{'id':prior['id'],'binding':deepcopy(prior['binding'])}} if replacement else {}),
                            'evidence':{'kind':'ordinary_source_property_definition','text':row['text'],'external_source':row['external_source']}})
                        accepted[surface]=row
                    except Gap as exc:reasons[surface]=str(exc)
                pending.pop(surface);progressed=True
            if not progressed:break
        # A later source definition may replace a reviewed RHS used earlier
        # in this pass. Recompile source aliases against that replacement;
        # reviewed dependents retain their independently validated bindings.
        replaced={surface for surface in accepted if surface in reviewed
                  and scratch.seed['properties'][surface]!=reviewed[surface]['binding']}
        if replaced-replacements:
            replacements.update(replaced);continue
        # A negative target may have become grounded later in this closure.
        # Rebuild without the challenged alias and its dependent interpretations.
        challenged={surface for surface in accepted if any(
            scratch.seed['properties'].get(row['known'])==scratch.seed['properties'][surface]
            for row in negative.get(surface,()))}
        denied_reviewed=set()
        for surface,prior in reviewed.items():
            for row in negative.get(surface,()):
                if scratch.seed['properties'].get(row['known'])==prior['binding']:
                    denied_reviewed.add(surface);reviewed_denials[row['id']]=(surface,row)
            choices=choices_for(surface,groups.get(surface,()),scratch.seed['properties'])
            if choices and len(choices)>1:conflicting_reviewed.add(surface)
        newly_hidden=(denied_reviewed|conflicting_reviewed)-hidden_reviewed
        if not challenged-blocked and not newly_hidden:break
        blocked.update(challenged);hidden_reviewed.update(newly_hidden)
    reasons.update({surface:'definition_target_ungrounded' for surface in pending})
    omitted=[{'source':row['external_source'],'reason':reasons[surface]}
             for surface,rows in groups.items() if surface not in accepted for row in rows]
    omitted.extend({'source':row['external_source'],'reason':'denied_reviewed_property_definition',
                    'reviewed_prior':{'id':reviewed[surface]['id'],'binding':deepcopy(reviewed[surface]['binding'])}}
                   for surface,row in reviewed_denials.values())
    return [_portable_definition(row) for row in accepted.values()],omitted


def _stage_source_definitions(engine,definitions):
    """Validate new definitions and reconstruct the episode before publishing."""
    from copy import copy
    from .acquisition import definition_entries
    preview=copy(engine);preview.definitions=dict(engine.definitions);preview.records=list(engine.records)
    rows=[]
    for portable in definitions:
        row=_definition_record(portable);old=preview.definitions.get(row['surface'])
        if old:
            if old.get('external_source') and _portable_definition(old)==portable:continue
            raise Gap('conflicting_lesson')
        if len(preview.definitions)>=64:raise Gap('definition_budget')
        if row['surface'] in preview.seed['kinds'] or row['surface'] in preview.seed['properties']:raise Gap('action_definition_collides_with_grounded_concept')
        if not definition_entries(preview.seed,preview.lessons,row):raise Gap('external_action_definition_not_revalidated')
        preview._apply('definition',row);rows.append(row)
    if not rows:return engine.w.fork(),rows
    world=preview._blank()
    for row in preview.records:preview._process(world,row)
    return world,rows


def _native_action_targets(engine):
    from .relational import active_gaps
    return {g['reason'].split(':',1)[1] for g in active_gaps(engine.w) if g['reason'].startswith(('unknown_action:','unknown_action_candidate:')) and g['reason'].split(':',1)[1] not in engine.w.forms}


def _document_action_targets(attempts):
    """Use only unresolved predicate anchors as retrieval hints, never bindings."""
    out=set()
    for item in attempts:
        detail=item.get('detail',{})
        reason=item['result']
        if detail.get('action_hint'):out.add(detail['action_hint'])
        if reason.startswith(('unknown_action:','unknown_action_candidate:')):out.add(reason.split(':',1)[1])
        for value in detail.get('fragments',[]):
            n=decode(value);roles=dict(n.roles);surface=roles.get('surface','')
            if n.predicate=='unresolved_action' or n.predicate=='unresolved_fragment' and roles.get('reason','').endswith('unknown_finite_predicate'):
                if surface:out.add(surface.split()[0])
    return {s for s in out if re.fullmatch('[a-z]+',s)}


def _learn_actions(engine,units,hints,passages,*,remaining,rounds):
    """Ground explicit definitions relevant to a native gap or blocked source."""
    from .acquisition import regular_forms
    groups={};negative={};attempts=[];learned=[];targets=set(hints);used=0
    for text,source in units:
        pair=_action_definition(text)
        if pair:groups.setdefault(pair[0],[]).append((pair[1:],{'text':text,'external_source':source}))
        else:
            pair=_negative_action_definition(text)
            if pair:negative.setdefault(pair[0],[]).append(source)
    def relevant(surface):
        forms={surface} if ' ' in surface else {f for f,_ in regular_forms(surface)}
        return bool(forms & targets) or any(re.search(r'(?<!\w)'+re.escape(f)+r'(?!\w)',p,re.I) for f in forms for p in passages)
    blocked=set()
    for surface in groups.keys()|negative.keys():
        old=engine.definitions.get(surface)
        if old and (surface in negative or any(key!=(old['known'],old.get('definition_object')) for key,_ in groups.get(surface,[]))):
            attempts.append({'surface':surface,'result':'competing_previously_admitted_definition','requires_review':True});blocked.add(surface)
    while used<rounds and remaining:
        options=[s for s in sorted(groups) if s not in blocked and relevant(s) and s not in engine.definitions and s not in engine.w.forms and s not in engine.w.seed.get('predicate_phrases',{})]
        if not options:break
        progress=False
        for surface in options:
            values=groups[surface]
            cost=len(values)+len(negative.get(surface,[]))
            if cost>remaining:remaining=0;break
            remaining-=cost
            if len({k for k,_ in values})!=1 or surface in negative:
                attempts.append({'surface':surface,'result':'competing_source_definitions'});blocked.add(surface);continue
            (known,obj),p=min(values,key=lambda x:(x[1]['external_source']['document'],x[1]['external_source']['unit']))
            # Resolve only through independently admitted source meanings, not
            # private lessons, user-specific events or statistical similarity.
            clean,accepted,_=_source_world(engine)
            target=clean.seed.get('predicate_phrases',{}).get(known,known)
            if target not in clean.forms:
                targets.add(known);attempts.append({'surface':surface,'dependency':known,'result':'definition_target_ungrounded'});continue
            try:
                _source_world(engine,accepted+[p],strict=True)
                _,rows=_stage_source_definitions(engine,[p])
            except Gap as exc:
                attempts.append({'surface':surface,'result':str(exc)});blocked.add(surface);continue
            if not rows:blocked.add(surface);continue
            engine._append('source_knowledge',{'definitions':rows,'records':[]});engine.w=engine._blank();engine.resume()
            learned.append(p);attempts.append({'surface':surface,'result':'admitted_action_definition','source':p['external_source']});used+=1;progress=True
            if used>=rounds or not remaining:break
        if not progress:
            # Dependencies discovered on this pass may themselves have a
            # source definition. Retry only if the frontier has expanded.
            if not any(s not in options and s not in blocked and relevant(s) and s not in engine.definitions and s not in engine.w.forms and s not in engine.w.seed.get('predicate_phrases',{}) for s in groups):break
    clean,_,_=_source_world(engine)
    pending=sorted(t for t in targets if t not in clean.forms and t not in clean.seed.get('predicate_phrases',{}))
    return learned,attempts,pending,remaining,used


def export_knowledge(engine):
    """Portable source-only snapshot, independently replayed without dialogue."""
    from .world import World
    from copy import deepcopy
    _ready(engine);world,definitions,omitted=_source_world(engine);accepted=[]
    for record in engine.records:
        if not record['active'] or record.get('kind') not in {'external_category','external_description','external_action_model'}:continue
        p=_portable_record(record);trial=world.fork()
        try:_checked_process(engine,trial,_row(engine,p,len(accepted)+1))
        except Gap as exc:omitted.append({'source':p['external_source'],'reason':str(exc)});continue
        world=trial;accepted.append(p)
    return {'profile':engine.PROFILE,'base_digest':engine.base_digest,'evidence':deepcopy(accepted),'action_definitions':deepcopy(definitions),'omitted':deepcopy(omitted)}


def import_knowledge(engine,bundle):
    """Re-decode the portable source snapshot, atomically, in a new episode."""
    from .world import World
    from copy import deepcopy
    _ready(engine)
    if not isinstance(bundle,dict) or bundle.get('profile')!=engine.PROFILE or bundle.get('base_digest')!=engine.base_digest or not isinstance(bundle.get('evidence'),list) or len(bundle['evidence'])>engine.MAX_UNITS:raise Gap('incompatible_shared_knowledge')
    clean,definitions,_=_source_world(engine,bundle.get('action_definitions',[]),strict=True);trial,new_definitions=_stage_source_definitions(engine,definitions);rows=[]
    seen={_identity(_portable_record(r)) for r in engine.records if r['active'] and r.get('external_source')}
    for i,p in enumerate(bundle['evidence'],1):
        if not isinstance(p,dict):raise Gap('invalid_shared_evidence')
        _checked_process(engine,clean,_row(engine,p,i))
        if _identity(p) in seen:continue
        row=_row(engine,p,len(engine.records)+len(rows)+1);_checked_process(engine,trial,row);rows.append(row);seen.add(_identity(p))
    if new_definitions:
        engine._append('source_knowledge',{'definitions':new_definitions,'records':rows});engine.w=engine._blank();engine.resume()
    elif rows:engine._append('append',rows);engine.resume()
    return {'imported':len(rows)+len(new_definitions),'imported_action_definitions':len(new_definitions),'source_only':True,'authorizes_action':False,'certifies_truth':False}


def acquire_support(engine,documents,*,topics=None,max_rounds=8,max_candidates=64):
    """Acquire missing categories and search related general support descriptions."""
    from .concepts import references
    from .world import World
    from copy import deepcopy
    _ready(engine);units=document_units(documents)
    if topics is None:topics=sorted({ent.kind for ent in engine.w.entities.values() if ent.display is None and ent.kind!='person'} | {q['subject']['name'] for q in engine.clarifications(limit=engine.MAX_UNITS) if q['kind']=='category'})
    if not isinstance(topics,(list,tuple)) or len(topics)>32 or any(not isinstance(t,str) or not 0<len(t)<=128 for t in topics):raise Gap('invalid_learning_topics')
    topics={Ref(t.casefold(),'kind') for t in topics}
    result=acquire(engine,documents,max_rounds=max_rounds,max_candidates=max_candidates)
    remaining=result['remaining_candidates'];attempts=[];descriptions=[];action_models=[];targets={};unresolved_units=[]
    patterns=[re.compile(r'(?<!\w)'+re.escape(t.name)+r'(?:s|es)?(?!\w)',re.I) for t in topics]
    contexts={}
    def source_key(source):return source['document'],source['unit']
    continuations={(source['document'],source['unit']-1) for text,source in units if re.match(r'^then\b',text,re.I)}
    terminal_results={'admitted_description','admitted_action_model','no_new_description','unrelated_native_topic','retained_context'}
    def admit_pass(candidates):
        nonlocal remaining
        # Reconstruct only portable evidence; customer context cannot license a
        # generic description, even during dependency acquisition.
        portable=export_knowledge(engine);clean,_,_=_source_world(engine,portable['action_definitions'],strict=True)
        for i,p in enumerate(portable['evidence'],1):_checked_process(engine,clean,_row(engine,p,i))
        trial=engine.w.fork();rows=[];retry=[]
        seen={_identity(_portable_record(r)) for r in engine.records if r['active'] and r.get('external_source')}
        for text,source in candidates:
            if not remaining:break
            remaining-=1
            try:
                kind='external_description';context=[]
                key=(source['document'],source['unit']);prior=contexts.get((key[0],key[1]-1),[])
                standalone_error=None
                try:standalone=description_claim(clean,text,informative=False)
                except Gap as exc:standalone=None;standalone_error=exc
                if prior:
                    try:
                        contextual=description_claim(clean,text,prior,informative=False)
                        if standalone is None or contextual!=standalone:context=list(prior)
                    except Gap as exc:
                        contextual=None
                        if standalone is None and (text.lstrip().lower().startswith('then ') or standalone_error.detail.get('fragments') is None):standalone_error=exc
                else:contextual=None
                try:
                    if contextual is not None and standalone is not None and contextual!=standalone:
                        raise Gap('source_context_competing_meanings',{'alternatives':[encode(standalone),encode(contextual)]})
                    node=contextual if contextual is not None else standalone
                    if node is None:raise standalone_error
                    contexts[key]=context+[text]
                    if len(contexts[key])>8:contexts.pop(key)
                    _description_contract(clean,node)
                except Gap as original:
                    if not original.detail.get('fragments'):raise
                    try:node,_=action_model_claim(clean,text)
                    except Gap as model_gap:
                        if model_gap.detail.get('dependencies'):raise
                        raise original
                    kind='external_action_model'
                # Publish the complete ordered request, not each of its
                # prefixes as a competing completed procedure. Keep the source
                # unit in the contextual frontier even if the next unit fails.
                if kind=='external_description' and source_key(source) in continuations:
                    attempts.append({'source':source,'result':'retained_context','detail':{'meaning':encode(node)}});continue
                if not topics.intersection(references(node)):raise Gap('unrelated_native_topic')
                p={'kind':kind,'text':text,'external_source':source,'projected':False,'meaning':encode(node)}
                if kind=='external_description' and context:p['context']=context
                if _identity(p) in seen:
                    attempts.append({'source':source,'result':'admitted_action_model' if kind=='external_action_model' else 'admitted_description',**({'detail':{'action_hint':dict(node.args[0].roles)['surface']}} if kind=='external_action_model' else {})});continue
                a=clean.fork();b=trial.fork()
                _checked_process(engine,a,_row(engine,p,clean.step+1))
                row=_row(engine,p,len(engine.records)+len(rows)+1);_checked_process(engine,b,row)
                clean,trial=a,b;rows.append(row);seen.add(_identity(p));attempts.append({'source':source,'result':'admitted_action_model' if kind=='external_action_model' else 'admitted_description',**({'detail':{'action_hint':dict(node.args[0].roles)['surface']}} if kind=='external_action_model' else {})})
            except Gap as exc:
                detail=exc.detail;attempts.append({'source':source,'result':str(exc),'detail':detail})
                if str(exc) not in {'no_new_description','unrelated_native_topic'}:contexts.pop((source['document'],source['unit']),None)
                deps=detail.get('dependencies',[])
                if deps and topics.intersection(references(decode(detail['meaning']))):
                    retry.append((text,source))
                    for dep in deps:
                        subject=decode(dep['subject']);key=subject.name
                        target=targets.setdefault(key,{'kind':'category','id':'document-category:'+key,'subject':dep['subject'],'requirements':[], 'targets':[], 'question':f'What kind of thing is {key}?','sources':[]})
                        for req in dep['requirements']:
                            if req not in target['requirements']:target['requirements'].append(req)
                        if source not in target['sources']:target['sources'].append(source);target['targets'].append(source)
        if rows:engine._append('append',rows);engine.resume()
        descriptions.extend(deepcopy(_portable_record(r)) for r in rows if r['kind']=='external_description')
        action_models.extend(deepcopy(_portable_record(r)) for r in rows if r['kind']=='external_action_model')
        return retry
    relevant_documents={source['document'] for text,source in units if any(p.search(text) for p in patterns)}
    selected=[(text,source) for text,source in units if source['document'] in relevant_documents and _action_definition(text) is None and _negative_action_definition(text) is None]
    unresolved_units=admit_pass(selected)
    failed={ (a['source']['document'],a['source']['unit']) for a in attempts if a['result'] not in terminal_results}
    blocked_units=[(text,source) for text,source in selected if (source['document'],source['unit']) in failed]
    action_hints=_native_action_targets(engine)|_document_action_targets(attempts)
    action_definitions,action_attempts,action_targets,remaining,used=_learn_actions(engine,units,action_hints,[t for t,_ in blocked_units],remaining=remaining,rounds=max_rounds-result['rounds_used'])
    result['rounds_used']+=used
    if action_definitions and remaining:unresolved_units.extend(admit_pass(blocked_units))
    # Use the original classifier and its source validation, not a second
    # learning store. Retry only blocked descriptions, within the same budget.
    if unresolved_units and remaining and result['rounds_used']<max_rounds:
        learned=acquire(engine,documents,max_rounds=max_rounds-result['rounds_used'],max_candidates=remaining,document_targets=tuple(targets.values()))
        for key in ('committed','attempts'):result[key].extend(learned[key])
        result['rounds_used']+=learned['rounds_used'];remaining=learned['remaining_candidates']
        if learned['committed']:admit_pass(blocked_units)
    final=export_knowledge(engine);clean,_,_=_source_world(engine,final['action_definitions'],strict=True)
    for i,p in enumerate(final['evidence'],1):_checked_process(engine,clean,_row(engine,p,i))
    pending=[t for t in targets.values() if not grounded(clean,decode(t['subject']))]
    latest={ (a['source']['document'],a['source']['unit']):a for a in attempts }
    active_action_hints=_native_action_targets(engine)|_document_action_targets(list(latest.values()))
    action_targets=sorted(t for t in action_targets if t in active_action_hints or any(a.get('dependency')==t for a in action_attempts) and t not in clean.forms and t not in clean.seed.get('predicate_phrases',{}))
    gaps=[{'source':source,'reason':'source_candidate_budget','detail':{},'questions':['Read the remaining source units before claiming comprehension.']} for _,source in selected if (source['document'],source['unit']) not in latest]
    for a in latest.values():
        if a['result'] in terminal_results:continue
        detail=a.get('detail',{});questions=[]
        for fragment in detail.get('fragments',[]):
            term=decode(fragment);r=dict(term.roles)
            if term.predicate=='unresolved_property':questions.append(f"What property does {r['surface']} describe here?")
            elif term.predicate=='unresolved_action':questions.append(f"What action does {r['surface']} describe here?")
            elif term.predicate=='unresolved_fragment':questions.append(f"What does '{r['surface']}' mean within this instruction?")
        questions.extend(t['question'] for t in pending if a['source'] in t['sources'])
        gaps.append({'source':a['source'],'reason':a['result'],'detail':detail,'questions':list(dict.fromkeys(questions)) or ['Which participant, condition or action is intended in this passage?']})
    queue=engine.clarifications(limit=engine.MAX_UNITS)
    return {**result,'descriptions':descriptions,'action_models':action_models,'description_attempts':attempts,'document_targets':pending,'document_gaps':gaps,'action_definitions':action_definitions,'action_attempts':action_attempts,'action_targets':action_targets,'remaining_candidates':remaining,'topics':sorted(t.name for t in topics),'open_questions':queue,'status':'open' if queue or gaps or pending or action_targets or any(a.get('requires_review') for a in action_attempts) else 'no_detected_gap'}


def _support_binding(engine,bindings):
    _ready(engine);world=engine.w
    from .model import atom
    if not isinstance(bindings,dict) or not 0<len(bindings)<=16:raise Gap('invalid_support_bindings')
    mapping={}
    for kind,ref in bindings.items():
        if not isinstance(kind,str) or not isinstance(ref,Ref) or ref not in world.entities or kind_evidence(world,ref,kind,world.step)[0] is not True:raise Gap('support_binding_type')
        mapping[Ref(kind,'kind')]=ref
    def bind(n):
        if isinstance(n,Ref):return mapping.get(n,n)
        if isinstance(n,Atom):
            if n.predicate=='possessed':return bind(dict(n.roles)['subject'])
            return atom(n.predicate,**{k:bind(v) for k,v in n.roles})
        if isinstance(n,Form):return Form(n.op,tuple(bind(a) for a in n.args),n.var,n.domain)
        return n
    return mapping,bind


def _possession(engine,node,bind):
    from .grounding import atoms
    from .model import atom
    possession=[];missing=[]
    for term in dict.fromkeys(a for a in atoms(node) if a.predicate=='possessed'):
        r=dict(term.roles);item,owner=bind(r['subject']),bind(r['owner'])
        alternatives=[engine.ask_meaning(atom('has',subject=owner,object=item)),engine.ask_meaning(atom('owner',subject=item,object=owner))]
        valid=[proof for proof in alternatives if proof['status']=='supported' and engine.verify(proof)]
        if not valid or any(proof['status'] in {'conflict','denied'} for proof in alternatives):missing.append(encode(term))
        else:possession.append(valid[0])
    return possession,missing


def _prerequisite_evidence(engine,action,mapping):
    """Project positive, atomic generic resource requirements onto a proposed act.

    A missing association is uncertainty, not proof of absence. This is a
    conservative planning check, not an entailment of feasibility or execution.
    """
    from .model import atom
    world=engine.w;rows=[];seen=set()
    if not isinstance(action,Atom):return rows
    actual=dict(action.roles);actor=actual.get('subject')
    if actor not in world.entities:return rows
    for node,occ in world.claims.values():
        if occ or not isinstance(node,Atom) or node.predicate!='prerequisite' or node in seen:continue
        seen.add(node);r=dict(node.roles);target=r['object'];resource=r['subject']
        if not isinstance(resource,Ref) or resource.sort!='kind':continue
        # An existential requirement may be relevant without applying to this
        # particular instance. Use its domain only for relevance, never as a
        # universal rule or as proof of the specialized requirement.
        scoped=isinstance(target,Form) and target.op=='exists' and isinstance(target.domain,Ref) and target.domain.sort=='kind' and isinstance(target.args[0],Atom)
        pattern=atom(target.args[0].predicate,**{k:target.domain if v==target.var else v for k,v in target.args[0].roles}) if scoped else target
        if not isinstance(pattern,Atom) or pattern.predicate!=action.predicate:continue
        from .relational import action_pattern_evidence
        if action_pattern_evidence(world,pattern,action,world.step,mapping) is None:continue
        # The specialized requirement includes native classification evidence
        # and any independently established opposing requirement.
        proof=engine.ask_meaning(atom('prerequisite',subject=resource,object=action))
        row={'requirement':encode(node),'source_proof':proof}
        rows.append(row)
        if proof['status']!='supported' or not engine.verify(proof):
            row['status']='disputed_requirement' if proof['status']=='conflict' else 'needs_requirement_scope' if scoped else 'needs_requirement_evidence'
            if scoped:row['scoped_source_proof']=engine.ask_meaning(node)
            continue
        def association(item):
            return [engine.ask_meaning(atom('has',subject=actor,object=item)),engine.ask_meaning(atom('owner',subject=item,object=actor))]
        def associated(proofs):
            return (any(p['status']=='supported' and engine.verify(p) for p in proofs)
                    and not any(p['status'] in {'denied','conflict'} for p in proofs))
        item=mapping.get(resource);evidence=None
        if item is None:
            # Infer only a unique, independently established local association.
            # A resource belonging to another actor is not a case binding.
            candidates=[]
            for ref,entity in world.entities.items():
                if entity.provisional or kind_evidence(world,ref,resource.name,world.step)[0] is not True:continue
                proofs=association(ref)
                if associated(proofs):candidates.append((ref,proofs))
            if len(candidates)!=1:
                row.update(status='needs_resource_binding',resource=encode(resource),candidates=[encode(r) for r,_ in candidates]);continue
            item,evidence=candidates[0];row['binding']='verified_association'
        row['resource']=encode(item)
        if evidence is None:evidence=association(item)
        available=engine.ask_meaning(atom('state',subject=item,dimension='available',value=True))
        row['association_proofs']=evidence;row['availability_proof']=available
        if any(p['status']=='conflict' for p in [*evidence,available]):row['status']='disputed_resource'
        elif not associated(evidence):row['status']='needs_resource_observation'
        elif available['status']=='denied' and engine.verify(available):row['status']='resource_obstructed'
        elif available['status']=='supported' and engine.verify(available):row['status']='resource_evidence_present'
        else:row['status']='needs_resource_observation'
    return rows


def _resource_blocker(rows):
    return next((r['status'] for r in rows if r['status']!='resource_evidence_present'),None)


def native_action_guards(engine,action):
    """Current action constraints, not a modal assertion or an execution."""
    from .model import atom
    from .transitions import role_shape
    if not isinstance(action,Atom):return []
    spec=engine.w.seed['frames'].get(action.predicate,{})
    if not spec or not role_shape(spec,dict(action.roles)):return []
    rows=[];roles=dict(action.roles)
    for role,dimension,value in spec.get('guards',()):
        bearer=roles[role]
        if bearer not in engine.w.entities:
            rows.append({'role':role,'dimension':dimension,'required':encode(value),'status':'unknown'});continue
        # Native guard values are positive/negative state requirements, not
        # interpretations of a speaker's intention.
        query=atom('state',subject=bearer,dimension=dimension,value=value)
        proof=engine.ask_meaning(query)
        status=proof['status']
        verified=engine.verify_support(proof) if status=='conflict' else engine.verify(proof) if status in {'supported','denied'} else False
        rows.append({'role':role,'dimension':dimension,'required':encode(value),'proof':proof,
                     'status':{'supported':'satisfied','denied':'violated','conflict':'disputed'}.get(status,'unknown') if verified else 'unknown'})
    return rows


def _guard_blocker(rows):
    states={r['status'] for r in rows}
    return 'disputed_action' if 'disputed' in states else 'action_obstructed' if 'violated' in states else 'needs_action_evidence' if 'unknown' in states else None


def support_options(engine,bindings):
    """Bind an explicitly sourced conditional action to a current case.

    A matched guard is evidence for considering an action, never permission,
    an actual action, or a prediction that its desired outcome will occur.
    """
    from .transitions import state_rows
    from .concepts import references
    from .grounding import constraints,atoms
    from .model import atom
    world=engine.w;mapping,bind=_support_binding(engine,bindings)
    out=[];seen=set()
    for record in engine.records:
        if not record['active'] or record.get('kind')!='external_description':continue
        if not any(world.traces[t].input_id==record['id'] for t in world.claims):continue
        node=decode(record['meaning'])
        if not isinstance(node,Form) or node.op!='if':continue
        guard,action=node.args
        directive=isinstance(action,Form) and action.op=='request'
        if directive:action=action.args[0]
        if not isinstance(action,Atom) or action.predicate not in world.seed['frames'] or not world.seed['frames'][action.predicate].get('forms') or world.seed['frames'][action.predicate].get('stative') or action.predicate=='acquire_state':continue
        kinds=set(references(node))
        if not kinds.intersection(mapping):continue
        if not kinds<=mapping.keys():
            out.append({'status':'needs_binding','missing':sorted(k.name for k in kinds-mapping.keys()),'source':record['external_source']});continue
        bound_guard,bound_action=bind(guard),bind(action)
        def state_formula(n):
            if isinstance(n,Form) and n.op in {'and','or'}:return all(state_formula(x) for x in n.args)
            return state_rows(n) is not None
        if not state_formula(bound_guard) or not constraints(world,bound_guard) or not constraints(world,bound_action):continue
        if (bound_guard,bound_action,directive) in seen:continue
        source=engine.ask_meaning(node)
        if source['status']!='supported' or not engine.verify(source):continue
        # A generic possessive is an actual binding prerequisite, not a
        # claim supplied by the document. Require verified local possession.
        possession,missing=_possession(engine,node,bind)
        if missing:
            out.append({'status':'needs_possession','missing':missing,'source':record['external_source'],'source_proof':source});continue
        evidence=engine.ask_meaning(bound_guard)
        status='candidate' if evidence['status']=='supported' and engine.verify(evidence) else 'not_applicable' if evidence['status']=='denied' and engine.verify(evidence) else 'disputed' if evidence['status']=='conflict' else 'needs_observation'
        requirements=_prerequisite_evidence(engine,bound_action,mapping) if status=='candidate' else []
        guards=native_action_guards(engine,bound_action) if status=='candidate' else []
        status=_guard_blocker(guards) or _resource_blocker(requirements) or status
        out.append({'status':status,'native_guards':guards,'condition':encode(bound_guard),'action':encode(bound_action),'source':record['external_source'],'source_proof':source,'condition_proof':evidence,'directive':directive,'possession_proofs':possession,'prerequisites':requirements});seen.add((bound_guard,bound_action,directive))
    return {'options':out,'authorizes_action':False,'predicts_success':False}


def support_progress(engine,bindings,*,after_step=0,goal=None):
    """Read-only projection of source requests onto audited episode events.

    No invented outcome, implicit ordering, or execution. The case boundary is
    explicit; same-step occurrences are conservatively not ordered here.
    """
    from .model import atom
    from .concepts import references
    from .grounding import constraints,atoms
    from .transitions import state_rows
    from .audit import verify_transitions
    world=engine.w;mapping,bind=_support_binding(engine,bindings)
    if not world.chronological or type(after_step) is not int or not 0<=after_step<=world.step:raise Gap('procedure_requires_case_boundary')
    if not verify_transitions(world)['valid']:raise Gap('observation_source_audit_failed')
    def state_formula(n):
        if isinstance(n,Form) and n.op in {'and','or'}:return all(state_formula(x) for x in n.args)
        return state_rows(n) is not None and all(r in world.entities for r,_,_ in state_rows(n)) and constraints(world,n)
    def proof_status(n,at=None):
        p=engine.ask_meaning(n,at=at)
        return (p['status'] if p['status'] in {'supported','denied','conflict'} and engine.verify(p) else 'unknown'),p
    # A goal is an intention, not an observed result. Infer only a unique
    # explicit, verified state-goal of the bound customer in this case.
    goal_source=None;goal_status='unspecified';goal_proof=None
    if goal is None:
        goals={dict(n.roles)['content']:n for tr,(n,occ) in world.claims.items()
               if world.traces[tr].step>after_step and isinstance(n,Atom) and n.predicate=='goal' and dict(n.roles).get('owner')==mapping.get(Ref('person','kind')) and state_formula(dict(n.roles)['content'])}
        if len(goals)==1:
            wanted,node=next(iter(goals.items()));status,goal_source=proof_status(node)
            if status=='supported':goal=wanted
        elif goals:goal_status='ambiguous_goal'
    if goal is not None:
        if not state_formula(goal):raise Gap('procedure_goal_requires_local_state')
        goal_status,goal_proof=proof_status(goal)
    def action(n):
        spec=world.seed['frames'].get(n.predicate,{}) if isinstance(n,Atom) else {}
        return bool(spec.get('forms') and not spec.get('stative') and n.predicate!='acquire_state' and constraints(world,n))
    def flatten(n):
        if isinstance(n,Form) and n.op=='before':return flatten(n.args[0])+flatten(n.args[1])
        if isinstance(n,Form) and n.op=='if' and state_formula(n.args[0]) and action(n.args[1]):return [(n.args[0],n.args[1])]
        if action(n):return [(None,n)]
        raise Gap('procedure_step_unresolved')
    plans=[];seen=set()
    for record in engine.records:
        if not record['active'] or record.get('kind')!='external_description':continue
        if not any(world.traces[t].input_id==record['id'] for t in world.claims):continue
        node=decode(record['meaning']);body=node;entry=None
        if isinstance(body,Form) and body.op=='if':entry,body=body.args
        if not isinstance(body,Form) or body.op!='request' or not isinstance(body.args[0],Form) or body.args[0].op!='before':continue
        if node in seen:continue
        seen.add(node)
        if len(plans)>=16:break
        kinds=set(references(node))
        if not kinds.intersection(mapping):continue
        row={'source':record['external_source'],'meaning':encode(node),'steps':[]}
        plans.append(row)
        if not kinds<=mapping.keys():row.update(status='needs_binding',missing=sorted(k.name for k in kinds-mapping.keys()));continue
        status,source=proof_status(node);row['source_proof']=source
        if status!='supported':row['status']='needs_source_evidence';continue
        possession,missing=_possession(engine,node,bind);row['possession_proofs']=possession
        if missing:row.update(status='needs_possession',missing=missing);continue
        try:
            steps=flatten(bind(body.args[0]));entry=bind(entry)
            if len(steps)>8 or entry is not None and not state_formula(entry):raise Gap('procedure_step_unresolved')
        except Gap as exc:row.update(status='needs_clarification',reason=str(exc));continue
        # A goal outside this procedure's participants is not a reason to
        # stop its steps or claim that the procedure is relevant to the goal.
        participants={v for a in atoms(bind(body)) for _,v in a.roles if isinstance(v,Ref) and v in world.entities}
        relevant_goal=goal is not None and all(r in participants for a in atoms(goal) for _,r in a.roles if isinstance(r,Ref) and r in world.entities)
        row['goal_relevant_participants']=relevant_goal
        if goal_status=='supported' and relevant_goal:
            row['status']='goal_met';continue
        if goal_status in {'conflict','ambiguous_goal'} and (relevant_goal or goal_status=='ambiguous_goal'):
            row['status']='needs_goal_clarification';continue
        cursor=after_step
        def matching(n):return next((ev for ev in world.events if ev.step>cursor and ev.meaning==n),None)
        if entry is not None:
            first=matching(steps[0][1]);status,evidence=proof_status(entry,first.step-1 if first else None);row['entry_proof']=evidence
            if status!='supported':row['status']='not_applicable' if status=='denied' else 'disputed' if status=='conflict' else 'needs_observation';continue
        for index,(guard,wanted) in enumerate(steps,1):
            ev=matching(wanted);item={'index':index,'action':encode(wanted)};row['steps'].append(item)
            if guard is not None:
                status,evidence=proof_status(guard,ev.step-1 if ev else None);item['condition_proof']=evidence
                if status=='denied':
                    # Cannot use a later observation to retroactively skip a
                    # branch and then count a preceding event as its successor.
                    cursor=ev.step if ev else world.step;item['status']='skipped';continue
                if status!='supported':item['status']=row['status']='disputed' if status=='conflict' else 'needs_observation';break
            if ev is None:
                requirements=_prerequisite_evidence(engine,wanted,mapping);item['prerequisites']=requirements
                guards=native_action_guards(engine,wanted);item['native_guards']=guards
                blocker=_guard_blocker(guards) or _resource_blocker(requirements)
                if blocker:item['status']=row['status']=blocker;break
                item['status']=row['status']='candidate';row['next_action']=item['action'];break
            status,evidence=proof_status(atom('occurred',event=ev.id,content=ev.meaning));item['occurrence_proof']=evidence
            if status!='supported':item['status']=row['status']='needs_observation';break
            cursor=ev.step;item.update(status='observed',event=encode(ev.id),step=ev.step)
        else:
            row['status']=('goal_not_met' if goal_status=='denied' else 'needs_observation') if relevant_goal else 'steps_completed'
    return {'plans':plans,'goal':encode(goal),'goal_status':goal_status,'goal_source':goal_source,'goal_proof':goal_proof,
            'after_step':after_step,'authorizes_action':False,'predicts_success':False,'certifies_causality':False}


def seek_support(engine,retrieve,*,approved_ids,topics=None,max_queries=8,max_candidates=64,_episode_targets=True):
    """Bounded knowledge-base adapter; the host owns networking and permissions.

    Only generic topic labels cross the adapter boundary, never raw transcript
    turns. Exact document IDs are approved by the caller, not by the provider.
    """
    _ready(engine)
    if not callable(retrieve) or not isinstance(approved_ids,(list,tuple,set)) or len(approved_ids)>64 or any(not isinstance(v,str) or not 0<len(v)<=2048 for v in approved_ids):raise Gap('invalid_approved_sources')
    if type(max_queries) is not int or not 0<=max_queries<=32 or type(max_candidates) is not int or not 0<=max_candidates<=256:raise Gap('invalid_acquisition_budget')
    if topics is None:topics=sorted({ent.kind for ent in engine.w.entities.values() if ent.display is None and ent.kind!='person'} | {q['subject']['name'] for q in engine.clarifications(limit=engine.MAX_UNITS) if q['kind']=='category'})
    if not isinstance(topics,(tuple,list)) or len(topics)>32 or any(not isinstance(t,str) or not 0<len(t)<=128 for t in topics):raise Gap('invalid_learning_topics')
    local_targets=[q['subject']['name'] for q in engine.clarifications(limit=engine.MAX_UNITS) if q['kind']=='category']+sorted(_native_action_targets(engine)) if _episode_targets else []
    pending=list(dict.fromkeys(local_targets+list(topics)));queried=[];docs={};rejected=[];runs=[];remaining=max_candidates
    while pending and len(queried)<max_queries and remaining:
        topic=pending.pop(0)
        if topic in queried:continue
        queried.append(topic);hits=retrieve(topic);document_units(hits)
        for doc in hits:
            if doc['id'] not in approved_ids:rejected.append(doc['id']);continue
            if doc['id'] in docs and doc!=docs[doc['id']]:raise Gap('approved_source_changed_during_search')
            docs[doc['id']]=doc
        result=acquire_support(engine,list(docs.values()),topics=topics,max_candidates=remaining);runs.append(result);remaining=result['remaining_candidates']
        # Follow a missing category prerequisite discovered by native decoding.
        for target in result['document_targets']:
            subject=target['subject']['name']
            if subject not in queried and subject not in pending:pending.append(subject)
        doc_action_hints=_document_action_targets(result['description_attempts'])|{a['dependency'] for a in result['action_attempts'] if a.get('dependency')}
        for subject in result['action_targets']:
            if (_episode_targets or subject in doc_action_hints) and subject not in queried and subject not in pending:pending.append(subject)
        for item in result['attempts']:
            subject=item.get('subject')
            if _episode_targets and subject and subject not in queried and subject not in pending:pending.append(subject)
    return {'queries':queried,'rejected_sources':rejected,'runs':runs,'remaining_candidates':remaining,'open_questions':engine.clarifications(limit=engine.MAX_UNITS),'certifies_truth':False,'authorizes_action':False}


def seek_goal(engine,retrieve,bindings,*,approved_ids,after_step=0,goal=None,max_queries=8,max_candidates=64):
    """Seek alternative documented procedures only for a verified unmet state goal.

    An existing viable step or missing observation is not evidence of failure.
    Retrieved candidates remain suggestions, never causal or execution claims.
    """
    from .grounding import atoms
    before=support_progress(engine,bindings,after_step=after_step,goal=goal)
    out={'before':before,'learning':None,'authorizes_action':False,'predicts_success':False,'certifies_causality':False}
    if before['goal_status']!='denied':return {**out,'status':'goal_met' if before['goal_status']=='supported' else 'needs_goal_evidence'}
    target=decode(before['goal']);bearers={dict(a.roles).get('subject') for a in atoms(target) if a.predicate=='state'}
    topics=sorted(k for k,r in bindings.items() if r in bearers)
    if not topics:return {**out,'status':'needs_goal_binding'}
    # Bind relevance through the known goal participant, not just any action
    # associated with the person; a new plan is only a possible alternative.
    relevant=[p for p in before['plans'] if p.get('goal_relevant_participants')]
    if any(p['status']=='candidate' for p in relevant):return {**out,'status':'candidate_available'}
    if any(p['status'] in {'needs_observation','disputed','needs_goal_clarification','needs_action_evidence','disputed_action'} for p in relevant):return {**out,'status':'needs_observation'}
    if any(p['status'] in {'needs_resource_binding','needs_resource_observation','needs_requirement_evidence','needs_requirement_scope','disputed_requirement','disputed_resource'} for p in relevant):return {**out,'status':'needs_resource_evidence'}
    # Try the native causal substrate before searching for another manual.
    # A caller-supplied desired state alone is not an established intention.
    if before['goal_source'] is not None:
        native=plan_goal(engine,target,owner=bindings.get('person'),bindings=bindings)
        if native['status']=='routes_found':return {**out,'status':'native_candidate_available','native_plan':native}
        if native['status']=='needs_action_evidence':return {**out,'status':'needs_observation','native_plan':native}
        out['native_plan']=native
    objective={'kind':'unmet_state_goal','topics':topics,'desired_states':[{'dimension':dict(a.roles)['dimension'],'value':encode(dict(a.roles)['value'])} for a in atoms(target) if a.predicate=='state'],'goal_proof':before['goal_proof']}
    # The adapter receives topic labels only, not the local goal proof or IDs.
    result=seek_support(engine,retrieve,approved_ids=approved_ids,topics=topics,max_queries=max_queries,max_candidates=max_candidates,_episode_targets=False)
    after=support_progress(engine,bindings,after_step=after_step,goal=target)
    return {**out,'status':'alternative_candidate' if any(p.get('goal_relevant_participants') and p['status']=='candidate' for p in after['plans']) else 'knowledge_gap_remains','learning_objective':objective,'learning':result,'after':after}


def plan_goal(engine,meaning,*,owner=None,bindings=None,max_steps=4,max_simulations=64):
    """Bounded effect-to-guard closure over existing native contracts, then rehearsal.

    Only deterministic, boolean-state native actions with fully grounded roles
    are in this profile. No inferred occurrence, authorization or global necessity.
    """
    from .model import atom
    from .transitions import actual_instance, instance_frame, possible_changes, state_rows
    _ready(engine);world=engine.w
    if type(max_steps) is not int or not 1<=max_steps<=8 or type(max_simulations) is not int or not 1<=max_simulations<=128:raise Gap('goal_plan_budget')
    owner=world.speaker if owner is None else owner
    if not actual_instance(world,owner) or not isinstance(meaning,(Atom,Form)):raise Gap('goal_plan_requires_local_owner')
    mapping={} if bindings is None else _support_binding(engine,bindings)[0]
    goal=atom('goal',owner=owner,content=meaning);proof=engine.ask_meaning(goal)
    result={'goal':encode(goal),'goal_proof':proof,'routes':[],'blockers':[],
            'committed':False,'authorizes_action':False,'actual_occurrence':False,
            'simulations':0,'search_complete':False,'shared_intermediate_actions':[],'open_constraints':[],
            'scope':'bounded deterministic native boolean transitions; expand observed obstructions only; no global necessity or authorization'}
    def finish(status,**extra):return {**result,'status':status,**extra}
    if proof['status']!='supported' or not engine.verify(proof):return finish('needs_goal_evidence')
    def modeled(action):
        spec=world.seed['frames'].get(action.predicate,{})
        if not spec or spec.get('stative') or spec.get('assign_result') or spec.get('property_effect'):return False
        roles=dict(action.roles);writes=spec.get('effects',())
        if not writes or any(type(v) is not bool or s in {'location','owner','available'} for _,s,v in writes):return False
        if any(type(v) is not bool for _,_,v in spec.get('guards',())):return False
        if not instance_frame(world,roles,spec) or roles.get('subject')!=owner:return False
        return set(possible_changes(spec,roles))<={(roles[r],s) for r,s,_ in writes}
    # Missing or disputed initial evidence is not a reason to change the
    # world to manufacture a known guard. Expand only verified obstructions.
    checked_guards={}
    def guard_targets(action):
        roles=dict(action.roles)
        for role,slot,value in world.seed['frames'][action.predicate].get('guards',()):
            address=(roles[role],slot,value)
            if address not in checked_guards:
                p=engine.ask_meaning(atom('state',subject=address[0],dimension=slot,value=value))
                checked_guards[address]=p['status']=='denied' and engine.verify(p)
            if checked_guards[address]:yield address
    target=state_rows(meaning);final_action=None
    if target is not None and len(target)==1 and type(target[0][2]) is bool and actual_instance(world,target[0][0]):
        target=target[0];current=engine.ask_meaning(meaning);result['state_proof']=current
        if current['status']=='conflict':return finish('disputed_goal_state')
        if current['status']=='supported' and engine.verify(current):return finish('goal_observed',search_complete=True)
        if current['status']=='supported' and not engine.verify(current):return finish('needs_goal_state_evidence')
        needed=[target]
    elif isinstance(meaning,Atom) and meaning.predicate in world.seed['frames'] and modeled(meaning):
        final_action=meaning;assessment=engine.assess_goal_action(meaning,owner=owner,bindings=bindings)
        if assessment['status']=='action_goal_observed':return finish('goal_observed',occurrence_proof=assessment['occurrence_proof'],search_complete=True)
        target=None;needed=list(guard_targets(meaning))
    else:return finish('unsupported_goal_profile')
    # Find producers of the goal and recursively of their required guards.
    # Bind only the effect bearer and the established goal actor; never guess
    # other participants. Existing plans() is the native effect index/lookup.
    candidates=[];seen=set();visited=set()
    if final_action is not None:candidates.append(final_action);seen.add(final_action)
    while needed:
        ref,slot,value=needed.pop(0)
        if (ref,slot,value) in visited:continue
        if len(visited)>=32:return finish('search_budget_exhausted')
        visited.add((ref,slot,value))
        for row in world.plans(atom('state',subject=ref,dimension=slot,value=value)):
            name=row['frame'];spec=world.seed['frames'][name];roles={'subject':owner}
            effect_role=next(iter(row['bound']))
            if effect_role=='subject' and owner!=ref:continue
            roles[effect_role]=ref
            if set(roles)!=set(spec['roles']) or any(kind_evidence(world,r,spec['roles'][k],world.step)[0] is not True for k,r in roles.items()):continue
            action=atom(name,**roles)
            if action in seen or not modeled(action):continue
            seen.add(action);candidates.append(action)
            needed.extend(guard_targets(action))
            if len(candidates)>32:return finish('search_budget_exhausted')
    # An explicit negative permission/capability/possibility or unresolved
    # resource requirement excludes a route. Unknown permission is not approval.
    eligible=[];evidence={}
    for action in candidates:
        resources=_prerequisite_evidence(engine,action,mapping)
        modals={sense:engine.ask_meaning(Form(sense,(action,))) for sense in ('permitted','capable','possible')}
        blocker=_resource_blocker(resources)
        if not blocker:
            blocker=next(('modal_'+sense+'_'+p['status'] for sense,p in modals.items() if p['status'] in {'denied','conflict'}),None)
        evidence[action]={'resources':resources,'modals':modals}
        if blocker:result['blockers'].append({'action':encode(action),'status':blocker,**evidence[action]})
        else:eligible.append(action)
    # Use the same native sequence simulator for every proposed route, rather
    # than inventing state or treating a guard as an observation. Search in
    # increasing length; keep all found shortest routes within the budget.
    frontier=[()];failures=set();open_guards=set()
    for depth in range(1,max_steps+1):
        following=[]
        for prefix in frontier:
            for action in eligible:
                if action in prefix:continue # finite, non-repeating boolean profile
                if result['simulations']>=max_simulations:return finish('routes_found' if result['routes'] else 'search_budget_exhausted')
                route=(*prefix,action);sim=engine.simulate_sequence(route);result['simulations']+=1
                if sim['status']!='compatible':
                    failed=sim['steps'][-1];roles=dict(decode(failed['meaning']).roles)
                    for guard in failed['guards']:
                        if guard['status'] not in {'unknown','disputed'}:continue
                        constraint=(roles[guard['role']],guard['dimension'],decode(guard['required']),guard['status'])
                        if constraint not in open_guards:
                            open_guards.add(constraint);result['open_constraints'].append({'bearer':encode(constraint[0]),'dimension':constraint[1],'required':encode(constraint[2]),'status':constraint[3]})
                    key=(action,sim['status'])
                    if key not in failures:
                        failures.add(key);result['blockers'].append({'action':encode(action),'status':sim['status'],'simulation':sim})
                    continue
                reached=action==final_action if final_action is not None else any((decode(r['subject']),r['dimension'],decode(r['value']))==target for r in sim['state'])
                if reached:result['routes'].append({'actions':encode(route),'simulation':sim,'action_evidence':[evidence[a] for a in route]})
                else:following.append(route)
        if result['routes']:
            shared=set(decode(result['routes'][0]['actions'])[:-1])
            for row in result['routes'][1:]:shared.intersection_update(decode(row['actions'])[:-1])
            return finish('routes_found',search_complete=True,shared_intermediate_actions=encode(sorted(shared,key=str)))
        if not following:
            status='needs_action_evidence' if open_guards else 'no_modeled_route'
            return finish(status,search_complete=True)
        frontier=following
    return finish('search_budget_exhausted')
