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

def action_model_claim(world,text):
    """Decode an explicit generic consequence without grounding the unknown verb.

    Return the original open graph and the decoder's local participant bindings.
    No alias, event, or predicted state becomes a source fact.
    """
    from .language import Grounder
    from .concepts import action_rule_parts, references
    from .reasoning import free_vars
    if len(text)>4096 or len(split_units(text))!=1:raise Gap('description_requires_one_unit')
    view=world.fork();view.chronological=False;view.speaker=view.addressee=view.focus=None
    view.discourse_participants=();view.discourse_focus=None;view.discourse_input='';view.discourse_step=-1
    view.entities={};view.history={};view.events=[];view.decoding_observer=None
    view.interpretation_refs=[];view.instructional_scope=True
    node,occ=Grounder(view).decode(text)
    parts=action_rule_parts(node)
    if occ or view.entities or view.events or view.history or view.claims!=world.claims or free_vars(node) or parts is None:
        raise Gap('external_action_model_scope')
    guard,result=parts
    missing={r for r in references(guard) if not grounded(world,r)}
    if missing:
        raise Gap('external_action_model_ungrounded_participant',{'meaning':encode(node),'dependencies':[{'subject':encode(r),'requirements':[]} for r in sorted(missing,key=lambda r:r.name)]})
    return node,tuple(view.interpretation_refs)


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
    """Explicit equivalence, not paraphrase inference or a new action schema."""
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN,FUNCTION_WORDS
    match=re.fullmatch(r'\s*(?:to )?([a-z]+(?: [a-z]+){0,2}) means to ([a-z]+(?: [a-z]+){0,2}?)(?: (a|an) ([a-z]+(?: [a-z]+){0,2}))?\s*[.!]?\s*',text.casefold())
    if not match:return None
    surface,known,article,obj=match.groups()
    reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|FUNCTION_WORDS|{'not','never','always','can','must','may'}
    if surface==known or surface.split()[0] in reserved or known.split()[0] in reserved or set(surface.split()+known.split()) & {'not','never','and','or','if','unless','then','until'}:return None
    if obj and ' ' in surface:return None # do not generalize scoped phrase morphology
    return surface,known,article+' '+obj if obj else None


def _negative_action_definition(text):
    # Negated equivalence is counterevidence, never a positive lexical lesson.
    normalized,n=re.subn(r'\b(?:does not|doesn\'t) mean to\b','means to',text,count=1,flags=re.I)
    return _action_definition(normalized) if n else None


def _definition_record(portable):
    if not isinstance(portable,dict) or set(portable)!={'text','external_source'}:raise Gap('invalid_shared_action_definition')
    text,source=portable['text'],portable['external_source']
    if not isinstance(text,str) or not 0<len(text)<=4096 or not isinstance(source,dict) or set(source)!={'document','sha256','unit'} or not isinstance(source['document'],str) or not 0<len(source['document'])<=2048 or not isinstance(source['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',source['sha256']) or type(source['unit']) is not int or not 1<=source['unit']<=2048:raise Gap('invalid_shared_action_definition')
    pair=_action_definition(text)
    if pair is None:raise Gap('explicit_action_definition_required')
    surface,known,obj=pair
    return {**portable,**({'definition_object':obj} if obj else {}),'surface':surface,'known':known,'infinitive':True,'id':'lesson:external:'+_identity(portable)}


def _portable_definition(row):return {k:row[k] for k in ('text','external_source')}


def _source_world(engine,definitions=None,*,strict=False):
    """Rebuild a source-only lexicon using the same journal definition closure."""
    from .session import Engine
    from .world import World
    from .acquisition import definition_entries
    from copy import deepcopy
    if definitions is None:definitions=[_portable_definition(r) for r in engine.definitions.values() if r.get('external_source')]
    if not isinstance(definitions,list) or len(definitions)>64:raise Gap('definition_budget')
    if not definitions:return World(seed=deepcopy(engine.base_seed)),[],[]
    accepted=[];omitted=[];pending=[_definition_record(p) for p in definitions]
    if len({r['surface'] for r in pending})!=len(pending):raise Gap('conflicting_source_definitions')
    with Engine(seed=engine.base_seed,diagnostics=False) as scratch:
        while pending:
            progress=False
            for row in pending[:]:
                try:
                    if row['surface'] in scratch.seed['kinds'] or row['surface'] in scratch.seed['properties']:raise Gap('action_definition_collides_with_grounded_concept')
                    entries=definition_entries(scratch.seed,scratch.lessons,row)
                    if entries is None:continue
                    if not entries:raise Gap('action_definition_already_grounded')
                    scratch._apply('definition',row);accepted.append(_portable_definition(row))
                except Gap as exc:
                    omitted.append({'source':row['external_source'],'reason':str(exc)})
                pending.remove(row);progress=True
            if not progress:break
        omitted.extend({'source':r['external_source'],'reason':'definition_target_ungrounded'} for r in pending)
        if strict and omitted:raise Gap('external_action_definition_not_revalidated',{'omitted':omitted})
        return scratch._blank(),accepted,omitted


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
    from .acquisition import interaction_priorities
    targets=set()
    for gap in active_gaps(engine.w):
        if gap['detail'].get('open_interactions'):
            targets.update(r['surface'] for r in interaction_priorities(engine.w, gap) if r['preferred'])
        elif gap['reason'].startswith(('unknown_action:','unknown_action_candidate:')):
            targets.add(gap['reason'].split(':',1)[1])
    return targets.difference(engine.w.forms)


def _document_action_targets(attempts):
    """Use only unresolved predicate anchors as retrieval hints, never bindings."""
    out=set()
    for item in attempts:
        detail=item.get('detail',{})
        reason=item['result']
        out.update(row['surface'] for row in detail.get('open_interactions', ()) if row['preferred'])
        if detail.get('action_hint'):out.add(detail['action_hint'])
        if reason.startswith(('unknown_action:','unknown_action_candidate:')):out.add(reason.split(':',1)[1])
        for value in detail.get('fragments',[]):
            n=decode(value);roles=dict(n.roles);surface=roles.get('surface','')
            if n.predicate=='unresolved_action' or n.predicate=='unresolved_fragment' and roles.get('reason','').endswith('unknown_finite_predicate'):
                if surface:out.add(surface.split()[0])
    return {s for s in out if re.fullmatch('[a-z]+',s)}


def _missing_action_dependency(world, phrase):
    from .acquisition import modified_action_target
    target = world.seed.get('predicate_phrases',{}).get(phrase, phrase)
    if target in world.forms or modified_action_target(world.seed,phrase) is not None:
        return None
    head, space, tail = phrase.partition(' ')
    if space and head not in world.forms and any(
        tail in role.get('adverbials', {}) for frame in world.seed['frames'].values()
        for role in frame.get('adjuncts', {}).values()
    ):
        return head
    return phrase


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
            missing = _missing_action_dependency(clean, known)
            if missing:
                targets.add(missing);attempts.append({'surface':surface,'dependency':missing,'result':'definition_target_ungrounded'});continue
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
    pending=sorted({dep for t in targets if (dep:=_missing_action_dependency(clean,t)) is not None})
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
        if not isinstance(target,Atom) or target.predicate!=action.predicate or not isinstance(resource,Ref) or resource.sort!='kind':continue
        expected=dict(target.roles)
        if expected.keys()!=actual.keys():continue
        # Native kinds may match a known subtype. Exact case bindings, when
        # provided, remain authoritative; no cross-customer witness search.
        def applies(pattern,value):
            if not isinstance(pattern,Ref) or pattern.sort!='kind':return pattern==value
            if pattern in mapping:return mapping[pattern]==value
            return value in world.entities and kind_evidence(world,value,pattern.name,world.step)[0] is True
        if not all(applies(v,actual[k]) for k,v in expected.items()):continue
        proof=engine.ask_meaning(node);row={'requirement':encode(node),'source_proof':proof}
        rows.append(row)
        if proof['status']!='supported' or not engine.verify(proof):
            row['status']='disputed_requirement' if proof['status']=='conflict' else 'needs_requirement_evidence';continue
        item=mapping.get(resource)
        if item is None:
            row.update(status='needs_resource_binding',resource=encode(resource));continue
        row['resource']=encode(item)
        evidence=[engine.ask_meaning(atom('has',subject=actor,object=item)),engine.ask_meaning(atom('owner',subject=item,object=actor))]
        available=engine.ask_meaning(atom('state',subject=item,dimension='available',value=True))
        row['association_proofs']=evidence;row['availability_proof']=available
        if any(p['status']=='conflict' for p in [*evidence,available]):row['status']='disputed_resource'
        elif available['status']=='denied' and engine.verify(available):row['status']='resource_obstructed'
        elif any(p['status']=='supported' and engine.verify(p) for p in evidence) and available['status']=='supported' and engine.verify(available):row['status']='resource_evidence_present'
        else:row['status']='needs_resource_observation'
    return rows


def _resource_blocker(rows):
    return next((r['status'] for r in rows if r['status']!='resource_evidence_present'),None)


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
        status=_resource_blocker(requirements) or status
        out.append({'status':status,'condition':encode(bound_guard),'action':encode(bound_action),'source':record['external_source'],'source_proof':source,'condition_proof':evidence,'directive':directive,'possession_proofs':possession,'prerequisites':requirements});seen.add((bound_guard,bound_action,directive))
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
                blocker=_resource_blocker(requirements)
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
    if any(p['status'] in {'needs_observation','disputed','needs_goal_clarification'} for p in relevant):return {**out,'status':'needs_observation'}
    if any(p['status'] in {'needs_resource_binding','needs_resource_observation','needs_requirement_evidence','disputed_requirement','disputed_resource'} for p in relevant):return {**out,'status':'needs_resource_evidence'}
    objective={'kind':'unmet_state_goal','topics':topics,'desired_states':[{'dimension':dict(a.roles)['dimension'],'value':encode(dict(a.roles)['value'])} for a in atoms(target) if a.predicate=='state'],'goal_proof':before['goal_proof']}
    # The adapter receives topic labels only, not the local goal proof or IDs.
    result=seek_support(engine,retrieve,approved_ids=approved_ids,topics=topics,max_queries=max_queries,max_candidates=max_candidates,_episode_targets=False)
    after=support_progress(engine,bindings,after_step=after_step,goal=target)
    return {**out,'status':'alternative_candidate' if any(p.get('goal_relevant_participants') and p['status']=='candidate' for p in after['plans']) else 'knowledge_gap_remains','learning_objective':objective,'learning':result,'after':after}
