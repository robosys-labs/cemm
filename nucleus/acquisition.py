"""Reviewed acquisition of new native frames from repeated, explicit state contrasts.
Only a bounded, role-aligned assignment profile is induced. The same effect
interpreter executes the result; co-occurrence alone never admits a rule.
"""
from .model import Atom, Form, Ref, atom, decode, encode
from copy import deepcopy
import re
from .grounding import digest


def repeated_schema(world, surface):
    """Reviewed literal assignment projection of the shared observation stream."""
    samples=observation_samples(world,surface)
    gaps=[g for g in world.gaps if g['reason']=='unknown_action:'+surface]
    if not 2<=len(samples)<=16 or len(samples)!=len(gaps):return None
    from .audit import verify_transitions
    if not verify_transitions(world)['valid']:return None
    signatures=[];examples=[];rolesets={};objects=set()
    for sample in samples:
        roles=sample['participants'];rows=sample['rows']
        if set(roles)!={'subject','object'} or sample['duration'] is not None or not sample['complete_window'] or not rows:return None
        if any(type(a) is not bool or type(b) is not bool for a,b,_,_ in rows.values()):return None
        objects.add(roles['object'])
        for role,ref in roles.items():
            known={r.name for r in world.type_paths(ref,world.traces[sample['trace']].step-1)} & set(world.seed['kinds'])
            known.add('entity');rolesets[role]=rolesets.get(role,known)&known
        changes=tuple(sorted((r,d,b) for (r,d),(a,b,_,_) in rows.items() if a!=b))
        if not changes:return None
        signatures.append(changes)
        examples.append({'input':world.traces[sample['trace']].input_id,'roles':encode(roles),'changes':[
            {'role':r,'dimension':d,'before':a,'after':b,'traces':[ta[0],tb[0]]} for (r,d),(a,b,ta,tb) in sorted(rows.items())]})
    if len(objects)<2 or len(set(signatures))!=1:return None
    types={}
    for role,kinds in rolesets.items():
        minimal=[k for k in sorted(kinds) if not any(k!=other and k in world.ancestors(other) for other in kinds)]
        if len(minimal)!=1:return None
        types[role]=minimal[0]
    spec={'forms':[],'roles':types,'pattern':['object'],'effects':[list(row) for row in signatures[0]],'distinct':[['subject','object']]}
    for f in world.seed['frames'].values():
        if f.get('stative') or f['pattern']!=spec['pattern'] or set(f['roles'])!=set(types):continue
        if all(f['roles'][r] in world.ancestors(k) for r,k in types.items()) and sorted(f['effects'],key=str)==sorted(spec['effects'],key=str):return None
    return {'schema':spec,'frame':'acquired:'+digest(spec)[:24],'surface':surface,'examples':examples,
            'through':max(world.traces[t].step for x in examples for c in x['changes'] for t in c['traces']),
            'status':'hypothesis','relation':'repeated_state_contrast'}


def regular_forms(surface):
    past=surface+'d' if surface.endswith('e') else surface[:-1]+'ied' if re.search(r'[^aeiou]y$',surface) else surface+'ed'
    third=surface[:-1]+'ies' if re.search(r'[^aeiou]y$',surface) else surface+'es' if surface.endswith(('s','sh','ch','x','z','o')) else surface+'s'
    forms=[(surface,False),(third,False)]
    if not re.search(r'[^aeiou][aeiou][bcdfghjklmnpqrstvwxyz]$',surface) or surface.endswith(('w','x','y')):forms.append((past,True))
    return forms


def property_lesson_entry(seed,forms,lessons,surface,known):
    """Validate one explicit property equivalence against its native binding.

    Reviewed teaching and disposable reading lexicons share this contract.
    The caller supplies the lesson's authority, source identity and lifecycle.
    """
    from .world import Gap
    if not isinstance(surface,str) or not isinstance(known,str):raise Gap('invalid_property_lesson')
    surface=surface.casefold();known=known.casefold()
    if not all(part.isalpha() for part in surface.split('-')) or known not in seed['properties']:raise Gap('invalid_property_lesson')
    binding=seed['properties'][known]
    if surface in seed['properties']:
        if seed['properties'][surface]!=binding:raise Gap('conflicting_property_lesson')
        return None
    from .language import ARTICLE,BE,HAVE,AUX,PRONOUN
    reserved=ARTICLE|BE|HAVE|AUX|PRONOUN|set(forms)|set(seed['modal_forms'])|set(seed['kinds'])
    if surface in reserved or len(lessons)>=64:raise Gap('invalid_property_lesson')
    return {'surface':surface,'known':known,'binding':deepcopy(binding),
            'depends_on':lessons.get(known,{}).get('id')}


def reviewed_property_view(base_seed,records):
    """Revalidate a bounded reviewed lexical view, without borrowing live state.

    A lesson keeps its original native binding and dependency identity. Source
    declarations cannot fill a missing reviewed dependency or authenticate it.
    """
    from .world import Gap
    if not isinstance(records,(list,tuple)) or len(records)>64:raise Gap('reviewed_property_budget')
    seed=deepcopy(base_seed);lessons={};pending=deepcopy(list(records))
    forms={form for spec in seed['frames'].values() for form in spec['forms']}
    if (any(not isinstance(row,dict) or not isinstance(row.get('surface'),str)
            or not isinstance(row.get('id'),str)
            or not re.fullmatch(r'property_lesson:[0-9]+:'+re.escape(row['surface']),row['id']) for row in pending)
        or len({row['surface'] for row in pending})!=len(pending)):
        raise Gap('invalid_reviewed_property_knowledge')
    while pending:
        progressed=False
        for row in pending[:]:
            if row.get('known') not in seed['properties']:continue
            entry=property_lesson_entry(seed,forms,lessons,row['surface'],row['known'])
            if (entry is None or digest(entry['binding'])!=digest(row.get('binding'))
                or entry['depends_on']!=row.get('depends_on')):
                raise Gap('invalid_reviewed_property_dependency')
            lessons[row['surface']]={**row,**entry}
            seed['properties'][row['surface']]=deepcopy(entry['binding'])
            pending.remove(row);progressed=True
        if not progressed:raise Gap('reviewed_property_dependency_unavailable')
    return lessons


def _parameterized_result_entries(seed,lessons,declaration,property_lessons):
    """Compile a source-owned result expression using native parameters.

    The bounded result profile permits a single state acquisition or
    maintenance on the controller or an explicitly introduced patient.
    Free parameters are not witnesses. No new effect schema is guessed.
    """
    argument=declaration.get('definition_object')
    if not (declaration.get('source_owned_expression') or declaration.get('reviewed_expression')) or argument not in {None,'something'}:return None
    from .model import Var
    from .world import World,Gap
    from .language import Grounder
    from .reasoning import free_vars
    from .transitions import state_rows
    from .grounding import constraints
    surface,known=declaration['surface'],declaration['known']
    phrases=seed.get('predicate_phrases',{});bindings=seed.get('predicate_expressions',{})
    target=phrases.get(known,known);prior=bindings.get(target)
    if prior is not None and prior.get('kind')=='meaning':return None
    controller=Var('@expression_subject','entity');patient=Var('@expression_object','entity');dependencies=[]
    if prior is not None and argument is None:
        template=decode(prior['template']);dependencies.extend(prior.get('dependencies',()))
    else:
        words=known.split()
        world=World(seed=seed);world.property_lessons=property_lessons or {}
        if argument=='something':
            if words.count('it')!=1 or not (world.forms.get(words[0]) or any(known.startswith(p+' ') for p in phrases)):return None
            world.meaning_focus=patient
        else:
            if len(words) not in {2,3} or len(words)==3 and words[1]!='not':return None
            if world.forms.get(words[0]) not in {'become','acquire_state'} or words[-1] not in seed['properties']:return None
        # Never close against a concurrently replaced property meaning.
        if set(words)&set(declaration.get('expression_pending_properties',())):return None
        try:template=Grounder(world).pred(controller,words,known,scoped=True)
        except Gap:return None
        if not isinstance(template,Atom):return None
        roles=dict(template.roles);state=template
        # A cause owns its result; it is not itself an assignment to either
        # controller or patient. Keep the entire embedded acquisition.
        if template.predicate=='cause' and set(roles)=={'subject','effect'} and roles['subject']==controller:
            state=roles['effect']
            if not isinstance(state,Atom) or state.predicate!='acquire_state':return None
        r=dict(state.roles);contract=seed['frames'].get(state.predicate,{})
        complement=contract.get('state_complement')
        if not complement or set(r)!=set(contract['roles']):return None
        bearer,condition=(r[key] for key in complement)
        expected=patient if argument=='something' else controller
        rows=state_rows(condition)
        if bearer!=expected or not rows or len(rows)!=1 or rows[0][0]!=expected:return None
        if template.predicate=='cause':
            if argument!='something' or r.get('subject')!=patient:return None
        elif state.predicate not in {'acquire_state','maintain'} or r.get('subject')!=controller:return None
        if free_vars(template)!=({controller,patient} if argument=='something' else {controller}) or not constraints(world,template):return None
        template=world.normalize(template)
        # The formal pronoun is a bound parameter, not a contextual
        # reference to an earlier observed entity.
        dependencies.extend(ref for ref in world.interpretation_refs if ref!='discourse:it')
        for key in (*words,*(p for p in phrases if known.startswith(p+' '))):
            if key in lessons:dependencies.append(lessons[key]['id'])
            if key in (property_lessons or {}):dependencies.append(property_lessons[key]['id'])
    if free_vars(template) not in ({controller},{controller,patient}):return None
    spec={'template':encode(template),'dependencies':list(dict.fromkeys(dependencies))}
    actual=bindings.get(phrases.get(surface,surface))
    if actual is not None:
        if actual['template']==spec['template']:return []
        raise Gap('conflicting_expression_meaning')
    entries=[];frame=template.predicate;dependency=lessons.get(known,{}).get('id')
    if ' ' in surface:
        if any(p==surface or p.startswith(surface+' ') or surface.startswith(p+' ') for p in phrases):raise Gap('conflicting_predicate_phrase')
        internal='@result:'+digest([surface,template])[:24]
        return [{'surface':surface,'frame':frame,'completed':False,'phrase_target':internal,
                 'expression':spec,'base':True,'id':declaration['id'],'depends_on':dependency,'evidence':declaration['text']}]
    existing={f:n for n,v in seed['frames'].items() for f in v['forms']}
    forms=[(surface,False)] if declaration.get('exact') else regular_forms(surface)
    for form,completed in forms:
        if form in existing:raise Gap('conflicting_lesson')
        entries.append({'surface':form,'frame':frame,'completed':completed,'expression':spec,
                        'base':form==surface,'id':declaration['id'],'depends_on':dependency,'evidence':declaration['text']})
    return entries


def _meaning_expression_entries(seed,lessons,declaration,property_lessons):
    """Compile an explicit reusable meaning from the existing native algebra.

    Formal participants belong to this declaration, never to the conversation
    in which it was read. The disposable decoder has no situated evidence or
    entities. A declaration can compose implemented meanings, but cannot
    install a new evaluator or assert that its subject has a cognitive state.
    """
    if not (declaration.get('source_owned_expression') or declaration.get('reviewed_expression')):
        return None
    from .model import Var
    from .world import World,Gap
    from .language import Grounder
    from .composition import compose
    from .reasoning import free_vars
    from .grounding import atoms
    from .grounding_contracts import compile_contract
    surface,known=declaration['surface'],declaration['known']
    argument=declaration.get('definition_object')
    if argument not in {None,'something','that something'}:return None
    phrases=seed.get('predicate_phrases',{});bindings=seed.get('predicate_expressions',{})
    target=phrases.get(known,known);prior=bindings.get(target)
    controller=Var('@expression_subject','entity');patient=Var('@expression_object','entity')
    world=World(seed=seed);world.chronological=False;world.descriptive_scope=True
    world.property_lessons=property_lessons or {}
    world.learned_forms={key:row['id'] for key,row in lessons.items()}
    world.learned_frames={row['frame']:row['id'] for row in lessons.values() if 'schema' in row}
    dependencies=[]
    if prior is not None and prior.get('kind')=='meaning' and argument is None:
        template=decode(prior['template'])
        parameters={role:decode(spec['variable']) for role,spec in prior['parameters'].items()}
        dependencies.extend(prior.get('dependencies',()))
        if known in lessons:dependencies.append(lessons[known]['id'])
    else:
        # A bare known verb is the existing exact-frame equivalence, not a
        # new zero-argument meaning. Its ordinary compiler preserves valency.
        if argument is None and (len(known.split())==1 or known in world.forms or known in phrases):return None
        parameters={'subject':controller}
        world.addressee=controller
        if argument=='something':
            parameters['object']=patient;world.meaning_focus=patient
        elif argument=='that something':
            content=Var('@expression_content','meaning')
            parameters['content']=content;world.expression_content=content;world.meaning_focus=content
        words=Grounder(world).tokens(known)
        if not 1<=len(words)<=48:raise Gap('grounding_definition_budget')
        if set(str(w).casefold() for w in words)&set(declaration.get('expression_pending_properties',())):
            return None
        try:
            grounder=Grounder(world)
            composed=compose(grounder,words,known,anchor=controller)
            if composed is None:template=grounder.pred(controller,words,known,scoped=True)
            else:
                template,completed=composed
                if completed:template=Form('past',(template,))
        except Gap as exc:
            # Retained declarations retry after related reading grounds their
            # dependencies. A failed decoding never installs a guessed body.
            if str(exc).startswith(('unknown_action:','unresolved_','missing_reference:',
                                    'predicate_scope_unresolved','action_valency_unresolved')):
                return None
            raise Gap('grounding_definition:'+str(exc)) from exc
        if world.entities or world.events or world.history or world.claims:
            raise Gap('grounding_definition_situated_content')
        if any(node.predicate.startswith('unresolved_') for node in atoms(template)):
            return None
        if free_vars(template)!=set(parameters.values()):
            raise Gap('grounding_definition_parameters')
        dependencies.extend(ref for ref in world.interpretation_refs
                            if ref not in {'discourse:it','discourse:you'} and not ref.startswith('seed:'))
    spec=compile_contract(world,template,parameters=parameters,
                          dependencies=tuple(dict.fromkeys(dependencies)))
    actual=bindings.get(phrases.get(surface,surface))
    if actual is not None:
        if actual.get('kind')=='meaning' and actual.get('id')==spec['id']:return []
        raise Gap('conflicting_expression_meaning')
    carriers=[node.predicate for node in atoms(template) if node.predicate in seed['frames']]
    frame=carriers[0] if carriers else spec['id'];dependency=lessons.get(known,{}).get('id')
    common={'frame':frame,'expression':spec,'id':declaration['id'],
            'depends_on':dependency,'schema_dependencies':list(spec['dependencies']),
            'evidence':declaration['text']}
    if not carriers:
        # A pure builtin composition still needs a surface predicate slot.
        # This private carrier is grammar only; invocation lowers to the
        # validated template before any assertion, observation or execution.
        common['schema']={'roles':{role:'meaning' if value['type']=='meaning' else 'entity'
                                  for role,value in spec['parameters'].items()},
                          'forms':[],'effects':[],'pattern':[role for role in spec['parameters'] if role!='subject'],
                          'concept_roles':[role for role,value in spec['parameters'].items() if value['accepts_open']],
                          'stative':spec['stative'],'derived_expression':True}
    if ' ' in surface:
        if any(p==surface or p.startswith(surface+' ') or surface.startswith(p+' ') for p in phrases):
            raise Gap('conflicting_predicate_phrase')
        return [{**common,'surface':surface,'completed':False,
                 'phrase_target':'@derived:'+digest([surface,spec['id']])[:24],'base':True}]
    existing={form:name for name,value in seed['frames'].items() for form in value['forms']}
    forms=[(surface,False)] if declaration.get('exact') else regular_forms(surface)
    entries=[]
    for form,completed in forms:
        if form in existing:raise Gap('conflicting_lesson')
        entries.append({**common,'surface':form,'completed':completed,'base':form==surface})
    return entries


def definition_entries(seed, lessons, declaration, *, property_lessons=None):
    """Resolve one reviewed lexical definition against the active meaning table.
    None means the target is still ungrounded; conflicts never overwrite forms.
    """
    from .world import Gap
    if 'native_composition' in declaration:
        from .native_extensions import composition_entries
        return composition_entries(seed, lessons, declaration)
    surface, known, infinitive = (declaration[k] for k in ('surface','known','infinitive'))
    expression=_parameterized_result_entries(seed,lessons,declaration,property_lessons)
    if expression is not None:return expression
    expression=_meaning_expression_entries(seed,lessons,declaration,property_lessons)
    if expression is not None:return expression
    if declaration.get('definition_object') in {'something','that something'}:return None
    bindings={f:n for n,s in seed['frames'].items() for f in s['forms']}
    # A reviewed phrase may refer to an existing predicate phrase. Do not
    # synthesize inflected multiword forms or silently lose lexical parameters.
    target=seed.get('predicate_phrases',{}).get(known,known)
    frame=bindings.get(target)
    if target in seed.get('predicate_expressions',{}):return None
    if seed.get('predicate_expressions',{}).get(seed.get('predicate_phrases',{}).get(surface,surface)) is not None:
        # A parameterized contract cannot compare equal to a bare frame.
        if frame is not None:raise Gap('conflicting_expression_meaning')
        return None
    if frame is None:return None
    if ' ' in surface:
        # Exact phrase equivalence is not a redefinition of its head verb.
        # Private reading can own that distinction; portable/reviewed
        # acquisition keeps its stricter collision boundary.
        private=declaration.get('source_owned_phrase',False)
        if (not declaration.get('external_source') and not private) or not infinitive or target not in {*seed['frames'][frame]['forms'][:1],*seed.get('imperative_aliases',())}:raise Gap('phrase_definition_requires_base_action')
        if any(p==surface or p.startswith(surface+' ') or surface.startswith(p+' ') for p in seed.get('predicate_phrases',{})):
            if seed.get('predicate_phrases',{}).get(surface)==target:return []
            raise Gap('conflicting_predicate_phrase')
        if surface.split()[0] in bindings and not private:raise Gap('phrase_shadows_existing_action')
        return [{'surface':surface,'frame':frame,'completed':False,'phrase_target':target,'base':True,
                 'id':declaration['id'],'depends_on':lessons.get(known,{}).get('id'),'evidence':declaration['text']}]
    dependency=lessons.get(known,{}).get('id')
    known=target
    domains=deepcopy(seed.get('action_role_domains',{}).get(known,{}))
    if declaration.get('definition_object'):
        from .external_learning import description_claim
        from .model import Atom, Form, Ref
        from .world import World
        from .relational import kind_evidence
        # Decode the RHS as a generic request, retaining its native role and
        # type rather than treating an object phrase as a universal synonym.
        world=World(seed=seed)
        node=description_claim(world,known+' '+declaration['definition_object']+'.')
        if not isinstance(node,Form) or node.op!='request' or not isinstance(node.args[0],Atom):raise Gap('action_definition_scope_unresolved')
        action=node.args[0];roles=dict(action.roles);obj=roles.get('object')
        if action.predicate!=frame or seed['frames'][frame]['pattern']!=['object'] or set(roles)!={'subject','object'} or roles['subject']!=Ref('person','kind') or not isinstance(obj,Ref) or obj.sort!='kind' or obj.name not in seed['kinds']:raise Gap('action_definition_scope_unresolved')
        if domains.get('object') and kind_evidence(world,obj,domains['object'],world.step)[0] is not True:raise Gap('action_definition_scope_widening')
        domains['object']=obj.name
    # Some surface verbs bind a structured property rather than a literal
    # subject role. Retain their declared lexical parameters when teaching an
    # alias; a frame name alone would lose direction and dimension.
    lexical={name:deepcopy(seed[name][known]) for name in seed.get('learnable_lexical_tables',()) if known in seed.get(name,{})}
    if 'subject' not in seed['frames'][frame]['roles'] and not lexical:raise Gap('frame_without_language_contract')
    # An explicit infinitive selects the non-past reading of a surface whose
    # shared tense contract is already declared. It does not infer a new tense
    # or make an otherwise completed-only form into an infinitive.
    if known in seed['completed_forms'] and not (infinitive and known in seed.get('same_form_tenses',())):
        if infinitive:raise Gap('completed_form_not_infinitive')
        forms=[(surface,True)]
    elif declaration.get('exact'):forms=[(surface,False)]
    elif not infinitive and known!=seed['frames'][frame]['forms'][0] and not lessons.get(known,{}).get('base') and not any(v.get('base') for v in lexical.values()) and not any(f!=known and not past and bindings.get(f)==frame for f,past in regular_forms(known)):
        forms=[(surface,False)]
    else:
        forms=regular_forms(surface)
    operators=[key for key,spec in seed.get('complement_operators',{}).items() if known in spec['forms']]
    from .language import alternate_frames
    alternatives=[] if domains else list(alternate_frames(seed,known,frame))
    entries=[]
    for form,completed in forms:
        parameters={name:{**value,'base':form==surface and len(forms)>1} for name,value in lexical.items()}
        if form in bindings:
            if bindings[form]!=frame or (form in seed['completed_forms'])!=completed:raise Gap('conflicting_lesson')
            for name,value in parameters.items():
                existing=seed.get(name,{}).get(form,{})
                if {k:v for k,v in existing.items() if k!='base'}!={k:v for k,v in value.items() if k!='base'}:raise Gap('conflicting_lexical_meaning')
            if domains!=seed.get('action_role_domains',{}).get(form,{}):raise Gap('conflicting_action_domain')
            if operators!=[key for key,spec in seed.get('complement_operators',{}).items() if form in spec['forms']]:raise Gap('conflicting_operator_meaning')
            if alternatives!=list(alternate_frames(seed,form,frame)):raise Gap('conflicting_valency_meaning')
            continue
        entries.append({'surface':form,'frame':frame,'completed':completed,'id':declaration['id'],
                        'evidence':declaration['text'],'depends_on':dependency or lessons.get(known,{}).get('id'),
                        'base':form==surface and len(forms)>1,**({'role_domains':domains} if domains else {}),**({'lexical_parameters':parameters} if parameters else {}),
                        **({'operator_bindings':operators} if operators else {}),**({'frame_bindings':alternatives} if alternatives else {})})
    return entries


def contextual_expectations(world, subject, at=None):
    """Transfer observed state/action associations across explicitly typed actors.

    Counts describe the eligible reported events, not calibrated probabilities
    or causal laws. Only past evidence and unconflicted active Boolean states
    participate. Reconstruction automatically revokes withdrawn experience.
    """
    from .model import Ref, atom
    at=world.step if at is None else at
    if not world.chronological or subject not in world.entities or world.entities[subject].provisional:return []
    kinds=world.type_paths(subject,at);bad={g['step'] for g in world.gaps if g['step']<=at}
    def state(ref,dim,end):
        rows=world.values(ref,dim,end)
        if not rows or len({v for v,_ in rows})!=1 or type(rows[0][0]) is not bool:return None
        # A known state is not a reliable contextual cue across unresolved input.
        if any(world.traces[tr].step<=step<=end for _,tr in rows for step in bad):return None
        return rows[0][0],tuple(tr for _,tr in rows)
    out=[]
    for ref,dim in world.history:
        if ref!=subject:continue
        current=state(subject,dim,at)
        if current is None:continue
        for kind in sorted(kinds,key=lambda r:r.name):
            if kind.name in {'entity','physical'}:continue
            samples=[]
            for event in world.events:
                if event.step>at or event.step in bad:continue
                actor=dict(event.meaning.roles).get('subject')
                if actor==subject or actor not in world.entities or world.entities[actor].provisional:continue
                path=world.type_paths(actor,event.step-1).get(kind)
                if not path:continue
                before=state(actor,dim,event.step-1)
                if before is None or before[0]!=current[0]:continue
                samples.append((event.meaning.predicate,actor,(event.trace,)+before[1]+path))
            for frame in sorted({f for f,_,_ in samples}):
                matching=[row for row in samples if row[0]==frame];actors={a for _,a,_ in matching}
                if len(actors)<2:continue
                evidence=tuple(dict.fromkeys(current[1]+kinds[kind]+tuple(t for _,_,ts in samples for t in ts)))
                out.append({'condition':encode(atom('state',subject=subject,dimension=dim,value=current[0])),
                            'actor_kind':kind.name,'frame':frame,'support':len(matching),'opportunities':len(samples),
                            'distinct_actors':len(actors),'evidence':list(evidence),'status':'hypothesis','relation':'context_expectation',
                            '_samples':tuple((f,a.name,ts[0]) for f,a,ts in samples)})
    # Enriching the taxonomy must not multiply the same experience. Retain the
    # most specific category when the entire actor/event sample set is identical.
    out=[row for row in out if not any(other is not row and row['frame']==other['frame']
         and row['condition']==other['condition'] and row['_samples']==other['_samples']
         and Ref(row['actor_kind'],'kind') in world.type_paths(Ref(other['actor_kind'],'kind'),at) for other in out)]
    for row in out:row.pop('_samples')
    return sorted(out,key=lambda x:(-x['support']/x['opportunities'],-x['support'],x['frame'],x['actor_kind']))


def expected_action_candidates(world,gap):
    """Suggest a compatible frame, without licensing an alias or a fact."""
    from .model import atom
    from .grounding import constraints
    fragment=decode(gap['detail'].get('meaning'))
    if not isinstance(fragment,Atom) or fragment.predicate!='unresolved_action':return []
    roles=dict(fragment.roles);surface=roles.pop('surface');subject=roles.get('subject')
    candidates={}
    for row in contextual_expectations(world,subject,gap['step']-1):
        frame=row['frame'];spec=world.seed['frames'][frame]
        if set(roles)!=set(spec['roles']) or not constraints(world,atom(frame,**roles)) or not spec['forms']:continue
        if frame in candidates:continue
        candidates[frame]={**row,'surface':spec['forms'][0],'compatible_roles':True,'candidate_meaning':encode(atom(frame,**roles))}
    return list(candidates.values())


def observation_roles(world,node,step):
    """Direct reported interaction in an ordered episode; NOT an event receipt."""
    from .transitions import actual_instance
    from .model import Number
    from .quantities import canonical
    if not world.chronological or not isinstance(node,Atom) or node.predicate!='unresolved_action':return None
    roles=dict(node.roles);surface=roles.pop('surface',None);duration=roles.pop('duration',None)
    if duration is not None and (not isinstance(duration,Number) or canonical(duration).unit!='s' or duration.value<=0):return None
    if not isinstance(surface,str) or not surface or set(roles) not in ({'subject'},{'subject','object'}):return None
    if len(set(roles.values()))!=len(roles) or not all(actual_instance(world,r,step-1) for r in roles.values()):return None
    return surface,roles,canonical(duration) if duration is not None else None


def observation_samples(world,surface,*,known_frame=False):
    """Shared bounded extraction of authenticated local state contrasts."""
    from collections import defaultdict
    from .concepts import retained_sources
    from .transitions import state_rows,state_value
    from .relational import kind_evidence
    from .world import Gap
    if not world.chronological:return []
    candidates=[]
    if known_frame:
        from .transitions import actual_instance
        for ev in world.events:
            if ev.meaning.predicate!=surface:continue
            roles=dict(ev.meaning.roles)
            if not set(roles) in ({'subject'},{'subject','object'}) or len(set(roles.values()))!=len(roles):continue
            if not all(actual_instance(world,r,ev.step-1) for r in roles.values()):continue
            if world.traces[ev.trace].rule!='source_meaning':continue
            candidates.append((ev.trace,roles,None))
    else:
        for tr,node in retained_sources(world,world.step):
            parts=observation_roles(world,node,world.traces[tr].step)
            if parts and parts[0]==surface:candidates.append((tr,parts[1],parts[2]))
    if not candidates:return []
    if len(candidates)>64:raise Gap('observation_sample_budget')
    by_step=defaultdict(list);blocked={g['step'] for g in world.gaps}
    blocked.update(e.step for e in world.events)
    for tr,(node,occ) in world.claims.items():
        t=world.traces[tr]
        if occ or t.rule!='source_meaning':blocked.add(t.step);continue
        rows=state_rows(node)
        if rows is None:blocked.add(t.step);continue
        for ref,slot,value in rows:
            try:value=state_value(world.seed,slot,value)
            except (Gap,ValueError,TypeError,ArithmeticError):blocked.add(t.step);continue
            by_step[t.step].append((ref,slot,value,tr))
    # Validated documentation admission is not an event in the customer
    # episode. It may intervene between a reported action and the answer to
    # an observation question; do not make that answer temporally unusable.
    from .situations import source_only_steps
    conceptual=source_only_steps(world)
    def window(step,direction,participants):
        values=defaultdict(dict);steps=0
        for i in range(step+direction,world.step+1 if direction>0 else 0,direction):
            if i in conceptual:continue
            if i in blocked or not by_step[i] or any(r not in participants for r,_,_,_ in by_step[i]):break
            steps+=1
            if steps>16:raise Gap('observation_window_budget')
            for r,s,v,tr in by_step[i]:values[r,s].setdefault(v,[]).append(tr)
        # Multiple reported values inside a block are ambiguous snapshots,
        # not evidence for whichever value happens to be processed last.
        return {k:(next(iter(v)),tuple(next(iter(v.values())))) for k,v in values.items() if len(v)==1},all(len(v)==1 for v in values.values())
    samples=[]
    for tr,roles,duration in candidates:
        step=world.traces[tr].step
        # Do not attribute a change to a retained interpretation if another
        # unresolved clause or a real occurrence shares its source step.
        if any(t.step==step and (not known_frame or t.trace!=tr) for t in world.events):continue
        if any(g['step']==step and not (known_frame and g['reason']=='unknown_effect_outcome' and g['detail'].get('claim')==tr or not known_frame and g['detail'].get('retained_trace')==tr) for g in world.gaps):continue
        if any(world.traces[t].step==step and (not known_frame or t!=tr) for t in world.claims):continue
        graph=world.kind_edges(step-1);types={};deps=[tr]
        for role,ref in roles.items():
            paths=world.type_paths(ref,step-1,graph)
            most=[k for k in paths if k.name!='entity' and not any(k!=other and k in world.type_paths(other,step-1,graph) for other in paths)]
            if len(most)!=1 or kind_evidence(world,ref,most[0].name,step-1)[0] is not True:break
            types[role]=most[0];deps.extend(paths[most[0]]);deps.append(world.entities[ref].introduction)
        else:
            before,ok1=window(step,-1,roles.values());after,ok2=window(step,1,roles.values());rows={}
            for role,ref in roles.items():
                for r,slot in sorted(before.keys() & after.keys(),key=lambda x:(x[0].name,x[1])):
                    if r!=ref:continue
                    a,ta=before[r,slot];b,tb=after[r,slot]
                    # Enum state values are portable; instance references aren't.
                    if isinstance(a,Ref) and a.sort=='entity' or isinstance(b,Ref) and b.sort=='entity':continue
                    rows[role,slot]=(a,b,ta,tb);deps.extend(ta+tb)
            samples.append({'trace':tr,'participants':roles,'types':types,'rows':rows,'dependencies':tuple(dict.fromkeys(deps)),
                            'ambiguous_window':not(ok1 and ok2),'complete_window':ok1 and ok2 and before.keys()==after.keys() and bool(rows),'duration':duration})
    return samples


def observational_models(world,surface,*,samples=None,include_unchanged=False):
    """Induce partial, noncausal transition hypotheses from source state contrasts."""
    from collections import defaultdict
    from .model import Number
    from .quantities import calculate
    groups=defaultdict(list)
    for sample in (observation_samples(world,surface) if samples is None else samples):groups[(tuple(sorted(sample['types'].items())),sample['duration'] is not None)].append(sample)
    profiles=[]
    for (key,timed),samples in groups.items():
        usable=[s for s in samples if s['rows']]
        if not usable:continue
        independent=any(set(a['participants'].values()).isdisjoint(b['participants'].values()) for i,a in enumerate(usable) for b in usable[i+1:])
        addresses=set.union(*(set(s['rows']) for s in usable));outcomes=[];effects=[]
        for role,slot in sorted(addresses):
            address=(role,slot);pairs=[s['rows'][address][:2] for s in usable if address in s['rows']]
            if not include_unchanged and not any(a!=b for a,b in pairs):continue
            choices=[]
            if include_unchanged and all(a==b for a,b in pairs):choices.append({'op':'preserve'})
            if len({b for _,b in pairs})==1:choices.append({'op':'assign','value':pairs[0][1]})
            if all(type(a) is bool and type(b) is bool and a!=b for a,b in pairs):choices.append({'op':'invert'})
            if all(isinstance(a,Number) and isinstance(b,Number) for a,b in pairs):
                try:
                    deltas={calculate('sub',b,a) for a,b in pairs}
                    if len(deltas)==1:choices.append({'op':'add','value':next(iter(deltas))})
                    ratios={calculate('div',b,a) for a,b in pairs if a.value}
                    if len(ratios)==1 and all(calculate('mul',a,next(iter(ratios)))==b for a,b in pairs):choices.append({'op':'mul','value':next(iter(ratios))})
                except (ValueError,ArithmeticError):pass
            if timed and all(isinstance(a,Number) and isinstance(b,Number) for a,b in pairs):
                try:
                    rates={calculate('div',calculate('sub',s['rows'][address][1],s['rows'][address][0]),s['duration']) for s in usable if address in s['rows']}
                    if len(rates)==1:choices.append({'op':'rate','value':next(iter(rates))})
                except (ValueError,ArithmeticError):pass
            covered=len(pairs)==len(usable)
            outcomes.append({'role':role,'dimension':slot,'observations':len(pairs),'all_paired_samples':covered,'alternatives':choices})
            if covered and len(choices)==1:effects.append({'role':role,'dimension':slot,**choices[0]})
        if not outcomes:continue
        ready=independent and len(usable)==len(samples) and len(effects)==len(outcomes) and all(s['complete_window'] for s in usable) and not any(s['ambiguous_window'] for s in samples)
        receipts=[{'action_trace':s['trace'],'participants':encode(s['participants']),'complete_window':s['complete_window'],'ambiguous_window':s['ambiguous_window'],
                   'observations':[{'role':r,'dimension':d,'before':encode(a),'after':encode(b),'before_traces':list(ta),'after_traces':list(tb)} for (r,d),(a,b,ta,tb) in sorted(s['rows'].items())],
                   'source_trace':world.explain_trace(s['dependencies']),**({'duration':encode(s['duration'])} if timed else {}),
                   **({'source_contrasts':encode(s['source_contrasts'])} if s.get('source_contrasts') else {})} for s in samples]
        profile={'surface':surface,'roles':encode(dict(key)),'mode':'observational_hypothesis','status':'hypothesis' if ready else 'underdetermined',
                 'sample_count':len(samples),'paired_samples':len(usable),'independent_participants':independent,
                 'outcomes':encode(outcomes),'effects':encode(effects) if ready else [],'observations':receipts,
                 **({'temporal':'explicit_duration'} if timed else {}),'rehearsal_ready':ready,'lexically_resolved':False,'candidate_contracts':[],
                 'scope':'local observed association; bounded assignment/inversion/addition/multiplication/rate families; causation and complete footprint unestablished'}
        # Question about the largest unresolved dependency; no fabricated proof.
        missing=next((x for x in outcomes if not x['all_paired_samples'] or len(x['alternatives'])!=1),None)
        profile['question']=('Which of the conflicting state observations is correct?' if any(s['ambiguous_window'] for s in samples) else
                             f"What happens to the {missing['role']}'s {missing['dimension']} when its starting value or elapsed time differs?" if missing and timed else
                             f"What happens to the {missing['role']}'s {missing['dimension']} when its starting value differs?" if missing else
                             'Can the result be reproduced with independent participants?' if not independent else
                             'Does this change result from the action itself, and what other states or resources change?')
        profile['id']=digest(profile);profiles.append(profile)
    return profiles


def observational_value(effect, initial=None, duration=None):
    """Pure evaluation of one learned native model family (no state write)."""
    from .quantities import calculate
    op=effect['op']
    if op=='assign':return effect['value']
    if op=='preserve':return initial
    if op=='invert':
        if type(initial) is not bool:raise ValueError('boolean_type')
        return not initial
    if op=='rate':return calculate('add',initial,calculate('mul',effect['value'],duration))
    return calculate(op,initial,effect['value'])


def descriptive_observation_parts(world,root):
    """Source-owned descriptive states and interactions, not occurrences.

    Do not unwrap hypothetical/modality/attribution scopes or guess the
    order of siblings. A direct past denial disputes a matching report. A known state is useful independently of an unknown type.
    """
    from .model import Atom,Form,Ref
    from .concepts import open_action_parts
    from .situations import descriptive_addresses
    from .language import unresolved
    from .transitions import state_rows,state_value,result_assignments,property_transition_rows
    from .world import Gap
    states={};actions=[];denials=[];opaque=False;others=set();contrasts=[]
    for address,n in descriptive_addresses(root):
        if isinstance(n,Atom) and n.predicate=='property_transition':
            rows=property_transition_rows(world,n)
            if rows is None:
                opaque=True;continue
            for ref,slot,initial,final in rows:
                if ref.sort!='entity' or ref not in world.entities:continue
                try:
                    initial=state_value(world.seed,slot,initial)
                    final=state_value(world.seed,slot,final)
                except (Gap,ValueError,TypeError,ArithmeticError):
                    opaque=True;continue
                contrasts.append((address,ref,slot,initial,final))
            continue
        rows=state_rows(n)
        if rows is None and isinstance(n,Atom):
            rows=result_assignments(world.seed['frames'].get(n.predicate,{}),dict(n.roles))
        if rows is not None:
            for ref,slot,value in rows:
                if ref.sort!='entity' or ref not in world.entities:continue
                try:value=state_value(world.seed,slot,value)
                except (Gap,ValueError,TypeError,ArithmeticError):continue
                states.setdefault((ref,slot),set()).add(value)
            continue
        if isinstance(n,Atom) and n.predicate=='isa':continue
        if isinstance(n,Form) and n.op=='not' and isinstance(n.args[0],Atom) and n.args[0].predicate=='isa':continue
        neg=isinstance(n,Form) and n.op=='not'
        body=n.args[0] if neg else n
        # A direct past denial can challenge a matching reported interaction
        # without identifying its exact event time. Other scopes stay opaque.
        if neg and isinstance(body,Form) and body.op=='past':body=body.args[0]
        info=open_action_parts(body,instances=True)
        if info is None and isinstance(body,Atom):
            spec=world.seed['frames'].get(body.predicate)
            roles=dict(body.roles)
            if spec and not spec.get('stative') and set(roles) in ({'subject'},{'subject','object'}) and all(isinstance(v,Ref) for v in roles.values()):
                info=(body.predicate,roles)
        if info and len(set(info[1].values()))==len(info[1]) and all(r.sort=='entity' and r in world.entities for r in info[1].values()):
            (denials if neg else actions).append((address,body,*info));continue
        # A fully owned, independently understood description can be skipped
        # when unrelated. An opaque or scoped source may hide an interaction.
        if isinstance(n,Atom) and not unresolved(n) and n.predicate in world.seed.get('relations',{}):
            others.update(v for _,v in n.roles if isinstance(v,Ref) and v.sort=='entity');continue
        if isinstance(n,Atom) and not unresolved(n) and world.seed['frames'].get(n.predicate,{}).get('stative'):
            others.update(v for _,v in n.roles if isinstance(v,Ref) and v.sort=='entity');continue
        opaque=True
    return states,actions,denials,others,opaque,contrasts


def active_observation_forecast(world,target,episodes,*,sample_limit=64):
    """Reuse the native observational learner for a preferred source episode.

    Each teaching contrast precedes this target in source order. Exact owner
    identity is sufficient; transfer requires independent native type evidence.
    The result is a next-state hypothesis, never a proposition in the current
    world or an authenticated occurrence. Source order is not causal proof.
    """
    from .model import Ref,decode,atom
    from .relational import kind_evidence
    from .concepts import match_action_model
    from .transitions import state_value
    from .world import Gap
    graph=world.kind_edges();surface=target['surface'];roles=target['roles']
    samples=[];ambiguous=set();deps=[target['trace']];truncated=False
    interference=set(target.get('forecast_intervening_unknown',()))
    deps.extend(sorted(interference))
    def role_type(ref):
        paths=world.type_paths(ref,world.step,graph)
        most=[k for k in paths if k.name!='entity' and not any(k!=other and k in world.type_paths(other,world.step,graph) for other in paths)]
        if len(most)==1:
            status,proof=kind_evidence(world,ref,most[0].name,world.step,graph=graph,provisional_identity=True)
            if status is True:return most[0],proof
        return ref,()
    for episode in reversed(tuple(episodes.values())):
        if episode['step']>=target['step'] or not episode['after']:continue
        if set(episode['roles'])!=set(roles):continue
        # Known native frame identity cannot be replaced by lexical similarity.
        if episode['known']!=target['known']:continue
        if target['known'] and episode['surface']!=surface:continue
        types={};proof=[]
        for role,ref in episode['roles'].items():
            k,p=role_type(ref);types[role]=k;proof.extend(p)
        if any(v.sort=='entity' and roles[k]!=v for k,v in types.items()):continue
        # An observation's distinct role owners are parameters, not aliases.
        # Their inferred kinds constrain each parameter independently: two
        # containers do not become one participant because they share a kind.
        # Keep the shared structural matcher (and its co-reference contract)
        # unchanged; exact individual constraints still apply above and here.
        fits=[match_action_model(world,surface,{role:roles[role]},
                                 {'surface':episode['surface'],'roles':{role:constraint}},
                                 subtypes=True,variants=not target['known'],provisional_identity=True)
              for role,constraint in types.items()]
        if any(fit is None for fit in fits):continue
        if len(samples)>=sample_limit:truncated=True;break
        proof.extend(t for fit in fits for traces in fit[1].values() for t in traces)
        rows={};local_ambiguous=set();sample_deps=[episode['trace'],*proof]
        visible_before=set();visible_after=set()
        def earlier(values):
            rows={v:[t for t in ts if world.traces[t].step<target['step']] for v,ts in values.items()}
            return {v:ts for v,ts in rows.items() if ts}
        for role,ref in episode['roles'].items():
            addresses={slot for r,slot in episode['before'] if r==ref}|{slot for r,slot in episode['after'] if r==ref}
            for slot in addresses:
                a=earlier(episode['before'].get((ref,slot),{}));b=earlier(episode['after'].get((ref,slot),{}))
                if a:visible_before.add((ref,slot))
                if b:visible_after.add((ref,slot))
                if len(a)>1 or len(b)>1:local_ambiguous.add((role,slot))
                if len(a)!=1 or len(b)!=1:continue
                x,ta=next(iter(a.items()));y,tb=next(iter(b.items()))
                rows[role,slot]=(x,y,tuple(ta),tuple(tb));sample_deps.extend((*ta,*tb))
        if not rows and not local_ambiguous:continue
        ambiguous.update(local_ambiguous)
        unknown={t for t in episode.get('intervening_unknown',()) if world.traces[t].step<target['step']}
        interference.update(unknown);sample_deps.extend(sorted(unknown))
        for values in (*episode['after'].values(),*episode['before'].values()):
            visible=earlier(values)
            if len(visible)>1:sample_deps.extend(t for ts in visible.values() for t in ts)
        samples.append({'trace':episode['trace'],'participants':episode['roles'],'types':types,'rows':rows,
                        'dependencies':tuple(dict.fromkeys(sample_deps)),'ambiguous_window':bool(local_ambiguous),
                        'complete_window':bool(rows) and visible_before==visible_after and not local_ambiguous and not unknown,'duration':None,
                        'source_contrasts':tuple(c for c in episode.get('source_contrasts',()) if world.traces[c['trace']].step<target['step'])})
        deps.extend(sample_deps)
    profiles=observational_models(world,surface,samples=samples,include_unchanged=True)
    outcomes={}
    for profile in profiles:
        profile.update(status='tentative',rehearsal_ready=False,effects=[],evidence_scope='preferred_source_description',
                       dependencies=tuple(dict.fromkeys(t for observation in profile['observations'] for t in observation['source_trace'])))
        profile['id']=digest({k:v for k,v in profile.items() if k!='id'})
        for row in decode(profile['outcomes']):
            addr=(row['role'],row['dimension']);ref=roles[addr[0]];slot=addr[1]
            entry=outcomes.setdefault(addr,{'subject':ref,'dimension':slot,'values':set(),'families':[], 'incomplete':False})
            initial=target.get('forecast_before',target['before']).get((ref,slot),{})
            if len(initial)==1:
                v,ts=next(iter(initial.items()));deps.extend(ts)
            else:v=None
            # No implicit initial-state assumption, even for assignment.
            if v is None or addr in ambiguous or not row['alternatives']:
                entry['incomplete']=True;continue
            for effect in row['alternatives']:
                try:result=state_value(world.seed,slot,observational_value(effect,v))
                except (Gap,ValueError,TypeError,ArithmeticError):entry['incomplete']=True;continue
                entry['values'].add(result);entry['families'].append(effect)
            entry['incomplete']|=not row['all_paired_samples'] or truncated or profile['paired_samples']!=profile['sample_count']
    forecast=[]
    for address,entry in sorted(outcomes.items()):
        values=entry.pop('values');possible=[atom('state',subject=entry['subject'],dimension=entry['dimension'],value=v) for v in sorted(values,key=repr)]
        if interference:entry['incomplete']=True
        status='ambiguous' if len(values)>1 else 'tentative' if values and not entry['incomplete'] else 'underdetermined'
        forecast.append({'role':address[0],**entry,'status':status,'possible_states':possible})
    return {'status':'observational_hypothesis' if forecast else 'needs_observation',
            'models':profiles,'predictions':forecast,'sample_count':len(samples),'truncated':truncated,
            'ambiguous_addresses':tuple(sorted(ambiguous)),
            **({'possible_interference':tuple(sorted(interference))} if interference else {}),
            'dependencies':tuple(dict.fromkeys(deps)),'causal_law':False,'actual_occurrence':False,'complete':False}


def observed_outcomes(world,frame):
    """Empirical conditional associations, including unchanged/failed outcomes.

    Reuse the existing authenticated before/after windows for known actions.
    These episode-local observations never assert a general causal rule.
    """
    from .audit import verify_transitions
    from .world import Gap
    if frame not in world.seed['frames']:raise Gap('unknown_native_frame')
    if not verify_transitions(world)['valid']:raise Gap('observation_source_audit_failed')
    groups={};incomplete=0
    for s in observation_samples(world,frame,known_frame=True):
        if not s['complete_window'] or s['ambiguous_window']:
            incomplete+=1;continue
        before=tuple((r,d,a) for (r,d),(a,b,_,_) in sorted(s['rows'].items()))
        after=tuple((r,d,b) for (r,d),(a,b,_,_) in sorted(s['rows'].items()))
        key=(tuple(sorted(s['types'].items())),before)
        g=groups.setdefault(key,{});g.setdefault(after,[]).append(s)
    result=[]
    for (types,before),outcomes in groups.items():
        samples=[s for ss in outcomes.values() for s in ss]
        independent=any(set(a['participants'].values()).isdisjoint(b['participants'].values()) for i,a in enumerate(samples) for b in samples[i+1:])
        result.append({'roles':encode(dict(types)),'condition':encode(before),'sample_count':len(samples),'independent_participants':independent,
                       'outcomes':[{'result':encode(after),'count':len(ss),'source_trace':world.explain_trace(tuple(dict.fromkeys(t for s in ss for t in s['dependencies'])))} for after,ss in outcomes.items()],
                       'status':'competing' if len(outcomes)>1 else 'observed_association',
                       'question':'What additional condition distinguishes these outcomes?' if len(outcomes)>1 else 'Can the outcome be reproduced under different conditions?'})
    return {'frame':frame,'groups':result,'incomplete_windows':incomplete,'certifies_causality':False,'authorizes_action':False}

# Experimental source-owned recursive structural acquisition. Native Atom/Form,
# typed variables, substitution and the existing rule evaluator are reused.
# A generalized structure is an assumption, never an assertion or learned law.
def recursive_relational_models(world, *, max_work=512, provisional_inputs=(), composed_examples=False, owned_premises=False, _state=None):
    """Anti-unify independently sourced, positively supported native examples.

    Exact scope/role shape only. Preserve shared references across nested
    operands; never combine separate source clauses into a causal example.
    Unknown type evidence is an open dependency, not a fabricated category.
    An internal exact-snapshot state resumes source/tree/pair work. It contains
    native terms and indices only; no World, iterator or suspended Python frame.
    """
    from .model import Var, atom
    from .grounding import constraints
    from .reasoning import free_vars, semantic_key
    from .relational import kind_evidence
    from .language import unresolved
    if type(max_work) is not int or not 1 <= max_work <= 4096:
        raise ValueError('recursive_acquisition_budget')
    if owned_premises and not getattr(world,'active_reading',False):raise ValueError('recursive_owned_source')
    # An explicit episode-local whitelist, never a global hypothetical bypass.
    # The caller must supply an isolated prefix and retain the exact sources in
    # the dependent branch. Default persistent acquisition remains unchanged.
    provisional_inputs=frozenset(provisional_inputs)
    if any(not isinstance(x,str) or not x.startswith(('hypothetical:continuous:','hypothetical:shared-evidence:')) for x in provisional_inputs):
        raise ValueError('recursive_provisional_source')
    state={} if _state is None else _state
    if not state:
        state.update(phase='scan',sources=tuple(world.claims),source=0,groups=[],group_index={},
                     group=0,pending=None,models={},types={},owners={},verified={},
                     graph=world.kind_edges(),work=0,pairs=0,completed_pairs=0)
    work=0;models=state['models'];graph=state['graph'];types=state['types'];owners=state['owners']
    def owner(tr):
        if tr in owners:return owners[tr]
        owners[tr]=None
        if not owned_premises:return None
        t=world.traces.get(tr);claim=world.claims.get(tr)
        if t is None or claim is None or claim[1] or t.rule!='source_meaning':return None
        record=getattr(world,'active_roots',{}).get(t.input_id)
        if record is None or record.get('occurrence'):return None
        from .situations import active_constituents
        for address,part,deps,preferred,scope in active_constituents(world,t.input_id,record):
            if preferred or scope is not None or world.normalize(part)!=claim[0]:continue
            owners[tr]={'source':t.input_id,'address':address,'meaning':part,
                        'root':record['root'],'root_trace':record['trace'],'trace':tr,
                        'dependencies':tuple(dict.fromkeys((tr,record['trace'],*deps)))}
            break
        return owners[tr]
    def walk(mode,*values):
        return {'mode':mode,'tasks':[('visit',*values)],'values':[],'slots':{}}
    def advance(task):
        """One recursive native visit, with compact postorder construction."""
        mode=task['mode'];stack=task['tasks'];values=task['values'];slots=task['slots']
        _,a,*other=stack.pop();b=other[0] if other else None
        if mode=='clean':
            if isinstance(a,Atom):
                roles=dict(a.roles)
                if a.predicate=='qualified' and set(roles)=={'content','occurrence'} and roles['occurrence'] is False:
                    stack.append(('visit',roles['content']));return
                stack.append(('atom',a.predicate,tuple(k for k,_ in a.roles)))
                stack.extend(('visit',v) for _,v in reversed(a.roles))
            elif isinstance(a,Form):
                stack.append(('form',a.op,a.var,a.domain,len(a.args)))
                stack.extend(('visit',v) for v in reversed(a.args))
            else:values.append(a)
        elif mode=='shape':
            if isinstance(a,Ref) and a.sort in {'entity','kind'}:values.append(('ref',a.sort))
            elif isinstance(a,Atom):
                if a.predicate not in world.seed['frames'] and a.predicate not in world.seed.get('relations',{}) and a.predicate not in {'in','state','has','isa'}:
                    raise ValueError('unregistered_meaning')
                stack.append(('shape_atom',a.predicate,tuple(k for k,_ in a.roles)))
                stack.extend(('visit',v) for _,v in reversed(a.roles))
            elif isinstance(a,Form):
                if a.op not in {'and','if'} or a.var is not None:raise ValueError('unsupported_scope')
                stack.append(('shape_form',a.op,len(a.args)))
                stack.extend(('visit',v) for v in reversed(a.args))
            else:values.append(('fixed',semantic_key(a)))
        elif a==b:values.append(a)
        elif isinstance(a,Ref) and isinstance(b,Ref) and a.sort==b.sort and a.sort in {'kind','entity'}:
            key=(a,b)
            if key not in slots:slots[key]=Var('r'+str(len(slots)),a.sort)
            values.append(slots[key])
        elif isinstance(a,Atom) and isinstance(b,Atom) and a.predicate==b.predicate and tuple(k for k,_ in a.roles)==tuple(k for k,_ in b.roles):
            stack.append(('atom',a.predicate,tuple(k for k,_ in a.roles)))
            stack.extend(('visit',v,w) for (_,v),(_,w) in reversed(tuple(zip(a.roles,b.roles))))
        elif isinstance(a,Form) and isinstance(b,Form) and a.op==b.op and a.var is None and b.var is None and len(a.args)==len(b.args):
            stack.append(('form',a.op,None,None,len(a.args)))
            stack.extend(('visit',v,w) for v,w in reversed(tuple(zip(a.args,b.args))))
        else:raise ValueError('structure_mismatch')
        while stack and stack[-1][0]!='visit':
            op,*fields=stack.pop();count=len(fields[1]) if op in {'atom','shape_atom'} else fields[-1]
            children=values[-count:] if count else []
            if count:del values[-count:]
            if op=='atom':values.append(atom(fields[0],**dict(zip(fields[1],children))))
            elif op=='form':values.append(Form(fields[0],tuple(children),fields[1],fields[2]))
            elif op=='shape_atom':values.append(('atom',fields[0],tuple(zip(fields[1],children))))
            else:values.append(('form',fields[0],tuple(children)))
    def evidenced_types(v):
        if v not in types:
            candidates=set(world.type_paths(v,graph=graph))
            if v.sort=='kind':candidates.add(v)
            types[v]={k:deps for k in candidates for state,deps in [kind_evidence(world,v,k.name,world.step,graph=graph)] if state is True and all(own_trace(t) for t in deps)}
        return types[v]
    def allowed_trace(trace):
        tentative={v['id'] for v in getattr(world,'source_assumptions',{}).values() if v.get('status')=='tentative'}
        return all((not str(t['input']).startswith('hypothetical') or t['input'] in provisional_inputs or owner(tr) is not None)
                   and not any(v in tentative or str(v).startswith('provisional:') for v in t['interpretation'])
                   and (not owned_premises or t['step']==0 or owner(tr) is not None)
                   for tr,t in trace.items())
    def own_trace(tr):return allowed_trace(world.explain_trace((tr,)))
    def source_ok(row):
        tr,raw,node=row
        if tr not in state['verified']:
            answer=world.ask(raw)
            valid=answer['proof_verified'] or owned_premises and owner(tr) is not None and answer.get('premise_derivation_valid')
            state['verified'][tr]=(answer['status']=='supported' and valid and not answer.get('dependency_conflicts')
                                  and tr in answer['trace'] and allowed_trace(answer['trace']) and constraints(world,node))
        return state['verified'][tr]
    def publish(pair):
        template=pair['template'];domains=pair['domains'];slots=pair['slots'];rule=None
        # Only an explicitly taught IF can yield a hypothetical rule. Joint
        # observations stay structural patterns, never acquired causal laws.
        if isinstance(template,Form) and template.op=='if':
            body,head=template.args
            def literals(n):
                if isinstance(n,Form) and n.op=='and':return all(literals(v) for v in n.args)
                return isinstance(n,Atom)
            if literals(body) and literals(head) and free_vars(head)<=free_vars(body) and all(d['kinds'] for d in domains):
                guards=tuple(atom('isa',subject=d['slot'],kind=k) for d in domains for k in d['kinds'])
                rule=Form('if',(Form('and',(body,*guards)),head))
                for slot in reversed(tuple(slots.values())):rule=Form('forall',(rule,),slot,None)
        key=digest([encode(template),encode(domains),encode(rule)])
        model=models.setdefault(key,{'id':key,'template':template,'domains':tuple(domains),'rule':rule,'examples':[],'status':'hypothesis'})
        for row in (pair['a'],pair['b']):
            if row[0] not in model['examples']:model['examples'].append(row[0])
        if owned_premises:
            traces=tuple(dict.fromkeys((*model['examples'],*(t for d in model['domains'] for t in d['traces']))))
            model['owned_sources']=tuple(owned for t in world.explain_trace(traces) if (owned:=owner(t)) is not None)
            model['learning_traces']=traces
    while work<max_work and state['phase']!='done':
        pending=state['pending']
        if pending is not None:
            task=pending.get('walk')
            if task is not None and task['tasks']:
                work+=1
                try:advance(task)
                except (ValueError,TypeError):
                    if pending['kind']=='pair':state['completed_pairs']+=1
                    state['pending']=None
                continue
            if pending['kind']=='source':
                if pending['stage']=='clean':
                    node=task['values'][0];raw=pending['row'][1]
                    if (isinstance(raw,Atom) and raw.predicate=='qualified'
                            and not (isinstance(node,Form) and node.op=='and')):
                        state['pending']=None;continue
                    pending.update(stage='shape',node=node,walk=walk('shape',node));continue
                node=pending['node'];key=task['values'][0]
                if not isinstance(node,Atom) or len(node.roles)>=2:
                    index=state['group_index'].get(key)
                    if index is None:
                        index=len(state['groups']);state['group_index'][key]=index
                        state['groups'].append({'rows':[],'left':0,'right':1})
                    state['groups'][index]['rows'].append((*pending['row'],node))
                state['pending']=None;continue
            if pending['stage']=='sources':
                row=(pending['a'],pending['b'])[pending['checked']]
                if row[0] not in state['verified']:work+=1
                if not source_ok(row):state['completed_pairs']+=1;state['pending']=None;continue
                pending['checked']+=1
                if pending['checked']==2:pending.update(stage='generalize',walk=walk('generalize',pending['a'][2],pending['b'][2]))
                continue
            if pending['stage']=='generalize':
                if not task['slots']:state['completed_pairs']+=1;state['pending']=None;continue
                pending.update(stage='domains',template=task['values'][0],slots=task['slots'],domains=[],walk=None)
            slots=tuple(pending['slots'].items());index=len(pending['domains'])
            if index<len(slots):
                work+=1;(x,y),slot=slots[index];xt,yt=evidenced_types(x),evidenced_types(y);common=set(xt)&set(yt)
                specific=sorted((k for k in common if not any(k!=j and k in world.type_paths(j,graph=graph) for j in common)),key=lambda k:k.name)
                deps=tuple(dict.fromkeys(t for k in specific for t in (*xt[k],*yt[k])))
                pending['domains'].append({'slot':slot,'kinds':tuple(specific),'traces':deps})
                continue
            publish(pending);state['completed_pairs']+=1;state['pending']=None;continue
        if state['phase']=='scan':
            if state['source']>=len(state['sources']):state['phase']='pairs';continue
            tr=state['sources'][state['source']];state['source']+=1;work+=1
            raw,occ=world.claims[tr]
            t=world.traces[tr]
            if occ or t.step==0 or t.rule not in {'source_meaning','native_observation'} or not own_trace(tr):continue
            if unresolved(raw) or free_vars(raw):continue
            if isinstance(raw,Atom) and raw.predicate in {'isa','state'}:continue
            if isinstance(raw,Atom) and raw.predicate=='qualified' and not composed_examples:continue
            state['pending']={'kind':'source','row':(tr,raw),'stage':'clean','walk':walk('clean',raw)}
            continue
        # One pair per shape group per turn. A large early group cannot hide
        # a smaller later relation while induction advances across calls.
        groups=state['groups']
        if not groups:state['phase']='done';continue
        index=state['group']%len(groups);group=groups[index];rows=group['rows'];work+=1
        if group['left']>=len(rows)-1:
            state['group']+=1
            if all(g['left']>=len(g['rows'])-1 for g in groups):state['phase']='done'
            continue
        a,b=rows[group['left']],rows[group['right']]
        group['right']+=1
        if group['right']>=len(rows):group['left']+=1;group['right']=group['left']+1
        state['group']+=1;state['pairs']+=1
        if world.traces[a[0]].input_id!=world.traces[b[0]].input_id:
            state['pending']={'kind':'pair','a':a,'b':b,'stage':'sources','checked':0}
        else:state['completed_pairs']+=1
    state['work']+=work
    return {'models':list(models.values()),'work':work,'exhausted':state['phase']!='done','committed':False,
            'progress':{'phase':state['phase'],'sources_scanned':state['source'],'source_count':len(state['sources']),
                        'pairs_started':state['pairs'],'pairs_checked':state['completed_pairs'],'total_work':state['work']}}


def recursive_relational_candidates(world, roles, models, *, limit=16, contexts=None, max_work=None):
    """Bind native role trees to learned positive patterns, without lexical equivalence.

    Scope-bearing templates are not projected to factual relations. All leaf
    bindings must be owned by the supplied source operands; no invented witness.
    """
    from .model import atom
    from .reasoning import match,substitute,free_vars
    from .grounding import constraints
    from .relational import kind_evidence
    result=[];exhausted=False;work=0
    for m in models:
        if max_work is not None and work>=max_work:exhausted=True;break
        work+=1
        pattern=m['template']
        context=(contexts or {}).get(m['id']);view=context[0] if context else world
        if not isinstance(pattern,Atom) or pattern.predicate not in world.seed['frames'] or set(dict(pattern.roles))!=set(roles):continue
        n=atom(pattern.predicate,**roles)
        b=match(pattern,n)
        if b is None or free_vars(substitute(pattern,b)) or not constraints(world,n) or not constraints(view,n):continue
        fit=[]
        for d in m['domains']:
            v=b.get(d['slot'])
            if not d['kinds']:fit.append({'slot':d['slot'],'kind':None,'state':None,'traces':()})
            for k in d['kinds']:
                state,deps=kind_evidence(view,v,k.name,view.step)
                fit.append({'slot':d['slot'],'kind':k,'state':state,'traces':deps})
        if any(x['state'] is False for x in fit):continue
        if len(result)>=limit:exhausted=True;break
        basis=tuple(m.get('learning_basis',()));requirements=tuple(m.get('source_requirements',basis))
        if context:
            # Role-fit evidence is itself source-owned and defeasible. Do not
            # use types learned on this path to activate a competing path.
            sources={t['input'] for t in view.explain_trace(tuple(t for x in fit for t in x['traces'])).values() if str(t['input']).startswith('hypothetical')}
            if not sources<=context[1].keys():continue
            for source in sorted(sources):
                req,roots=context[1][source];requirements=(*requirements,req);basis=(*basis,*roots)
        result.append({'meaning':n,'model':m['id'],'examples':m['examples'],'fit':fit,'status':'hypothesis',**({'learning_basis':tuple(dict.fromkeys(basis)),'source_requirements':tuple(dict.fromkeys(requirements))} if basis else {})})
    return {'candidates':result,'exhausted':exhausted,'work':work}


def _active_candidate_cursor(cache):
    return {'basis':cache['basis'],'source':0,'part':0,'model':0,
            'pending':None,'fallback':None,'fit':0,'fits':[],'yielded':0,
            'complete':not bool(cache['models']) and cache['model_search_complete']}


def _active_learning_cache(world,max_work):
    if not getattr(world,'active_reading',False):raise ValueError('active_learning_source')
    basis=world.active_attention.interpretation_basis(world)
    cache=getattr(world,'_active_relational_cache',None)
    if not (cache and cache.get('version')==3 and cache['basis']==basis):
        attention=world.active_attention
        target_sources={source for (source,_),target in attention.targets.items()
                        if target['kind']=='native_action' and target.get('scope') is None}
        sources=tuple(source for source,record in world.active_roots.items()
                      if source in target_sources and not record.get('occurrence'))
        cache={'version':3,'basis':basis,'models':[],'model_ids':set(),'sources':sources,
               'model_discovery':{},'model_progress':{},'model_search_complete':not bool(sources),
               'operand_search_complete':True,'parts':{},'total_candidates':None,'last_page':[],'queries':{}}
        cache['cursor']=_active_candidate_cursor(cache)
        if not sources:cache['total_candidates']=0
        world._active_relational_cache=cache
    if cache['model_search_complete']:return cache,0
    # Share the existing allowance with candidate work. A discovered model
    # can be used while other source/tree/pair work is still unfinished.
    learned=recursive_relational_models(world,max_work=max(1,max_work//2),owned_premises=True,
                                        _state=cache['model_discovery'])
    for model in learned['models']:
        if model['id'] in cache['model_ids']:continue
        cache['model_ids'].add(model['id'])
        # The first independently supported basis remains stable for every
        # published model. Later examples cannot silently change a candidate
        # or proof already computed against that source basis.
        cache['models'].append(deepcopy(model))
    cache['model_search_complete']=not learned['exhausted'];cache['model_progress']=learned['progress']
    return cache,learned['work']


def _active_candidate_parts(world,cache,index):
    """Reuse the same owned positive/scoped view, with a bounded source cache."""
    source=cache['sources'][index]
    if source in cache['parts']:return cache['parts'][source]
    from .concepts import guarded_action_view
    from .situations import active_constituents,active_occurrence_dependencies
    record=world.active_roots[source];attention=world.active_attention
    rows=[(*part,None) for part in active_constituents(world,source,record)]
    for (owner,address),target in attention.targets.items():
        if owner!=source or not target.get('learning_only') or not attention._source_current(world,owner,address):continue
        deps,preferred,scope=attention.action_owned[(owner,address)]
        checked=active_occurrence_dependencies(world,source,record,address,deps,world.step)
        if checked is not None:rows.append((address,target['fragment'],checked[0],preferred or checked[1],scope,target))
    parts=[]
    for address,part,deps,preferred,scope,scoped in rows:
        if scope is not None:continue
        view=guarded_action_view(part,instances=True)
        if view is not None:
            parts.append({'source':source,'address':address,'part':part,'dependencies':deps,
                          'preferred':preferred,'scoped':scoped,'roles':view['action'][1]})
    if len(cache['parts'])>=4:cache['parts'].pop(next(iter(cache['parts'])))
    cache['parts'][source]=parts
    return parts


def _finish_active_candidate(world,owned,candidate,model,fits):
    source=owned['source'];record=world.active_roots[source]
    fit_deps=tuple(dict.fromkeys(t for fit in fits for t in fit['traces']))
    fit_trace=world.explain_trace(fit_deps)
    if any(t['input']==source or any(str(v).startswith('provisional:') for v in t['interpretation'])
           for t in fit_trace.values()):return None
    dependencies=tuple(dict.fromkeys((record['trace'],*owned['dependencies'],*model['learning_traces'],*fit_deps)))
    assumption=candidate['meaning'];scoped=owned['scoped']
    if scoped is not None:
        def enclose(node,path):
            if not path:return assumption
            head,*tail=path
            if isinstance(node,Form):
                args=list(node.args);args[head]=enclose(args[head],tail)
                return Form(node.op,tuple(args),node.var,node.domain)
            fields=dict(node.roles);fields[head]=enclose(fields[head],tail)
            return atom(node.predicate,**fields)
        assumption=enclose(scoped['learning_envelope'],scoped['learning_path'])
    return {**candidate,'fit':fits,'status':'provisional_hypothesis',
            'assumption':assumption,'context':scoped['learning_envelope'] if scoped else owned['part'],
            'scoped':scoped is not None,'source':source,'address':owned['address'],
            'source_root':record['root'],'source_trace':record['trace'],
            'reference_preferred':owned['preferred'],'learning_sources':model['owned_sources'],
            'dependencies':dependencies,'trace':world.explain_trace(dependencies),
            'lexically_resolved':False,'certifies_truth':False}


def _next_active_candidate(world,cache,cursor,budget):
    """One resumable role binding; budget counts dispatch/fit work, not proof CPU.

    Models are outermost in the stream, so newly discovered models append
    opportunities without changing any already visited candidate ordinal.
    Replaying the exact-basis stream supplies compatible subsets with at most
    one pending candidate per cursor; no yielded catalogue is retained.
    """
    from .reasoning import match
    if cursor['basis']!=cache['basis']:raise ValueError('active_candidate_cursor_stale')
    def spend():
        if budget[0]<=0:return False
        budget[0]-=1;budget[1]+=1;return True
    while not cursor['complete']:
        if cursor['model']>=len(cache['models']):
            if cache['model_search_complete']:
                cursor['complete']=True;cache['total_candidates']=cursor['yielded']
            return None
        if cursor['source']>=len(cache['sources']):
            if not spend():return None
            cursor.update(model=cursor['model']+1,source=0,part=0)
            continue
        parts=_active_candidate_parts(world,cache,cursor['source'])
        if cursor['part']>=len(parts):
            if not spend():return None
            cursor.update(source=cursor['source']+1,part=0)
            continue
        owned=parts[cursor['part']]
        if cursor['pending'] is not None:
            candidate,model=cursor['pending'];bindings=match(model['template'],candidate['meaning']) or {}
            rejected=False
            while cursor['fit']<len(candidate['fit']):
                fit=candidate['fit'][cursor['fit']]
                if fit['kind'] is None:
                    cursor['fits'].append(fit);cursor['fit']+=1;continue
                if not spend():return None
                answer=world.ask(atom('isa',subject=bindings[fit['slot']],kind=fit['kind']))
                cursor['fit']+=1
                if answer['status'] in {'denied','conflict'} or answer.get('dependency_conflicts'):
                    rejected=True;break
                cursor['fits'].append({**fit,'signed_status':answer['status'],
                    'traces':tuple(dict.fromkeys((*fit['traces'],*answer.get('trace',{}))))})
            result=None if rejected else _finish_active_candidate(world,owned,candidate,model,cursor['fits'])
            cursor.update(pending=None,fit=0,fits=[],part=cursor['part']+1)
            if result is not None:
                cursor['yielded']+=1;return result
            continue
        if cursor['fallback'] is not None:
            model,credit=cursor['fallback']
            # A single structured model has one native object relation and
            # one binder. Reserve these two bounded steps across calls before
            # dispatching the existing exact-span nominal composer.
            while credit<2:
                if not spend():cursor['fallback']=(model,credit);return None
                credit+=1
            from .operand_frontier import compose_learned_relations
            from .meaning_graph import Choice
            text=world.active_roots[owned['source']]['source']
            _,detail=compose_learned_relations(world,text,(Choice(owned['part'],False,0.,True,text),),(model,),limit=1)
            cache['operand_search_complete']&=not detail['exhausted']
            cursor['fallback']=None
            if detail['candidates']:cursor['pending']=(decode(detail['candidates'][0]),model)
            else:cursor.update(part=cursor['part']+1)
            continue
        if not spend():return None
        model=cache['models'][cursor['model']]
        if any(owner['source']==owned['source'] for owner in model.get('owned_sources',())):
            cursor.update(part=cursor['part']+1);continue
        found=recursive_relational_candidates(world,owned['roles'],(model,),limit=1,max_work=1)
        if found['candidates']:cursor['pending']=(found['candidates'][0],model)
        elif (isinstance(owned['part'],Atom) and owned['part'].predicate=='unresolved_action'
              and 'attachment' in dict(owned['part'].roles)):
            cursor['fallback']=(model,0)
        else:cursor.update(part=cursor['part']+1)
    return None


def _active_discovery_status(cache):
    candidate_complete=cache['total_candidates'] is not None
    return {'discovery_complete':candidate_complete and cache['model_search_complete'] and cache['operand_search_complete'],
            'candidate_discovery_complete':candidate_complete,'pending_candidate_discovery':not candidate_complete,
            'model_search_complete':cache['model_search_complete'],'pending_model_discovery':not cache['model_search_complete'],
            'model_discovery_progress':deepcopy(cache.get('model_progress',{})),
            'operand_search_complete':cache['operand_search_complete'],
            'pending_discovery':not candidate_complete or not cache['model_search_complete'] or not cache['operand_search_complete']}


def refresh_active_relational_learning(world, *, max_work=512, limit=16):
    """Advance a bounded candidate page over exact, independently owned sources.

    Model induction, candidate and signed-fit continuations share the same
    bounded call without storing all candidate combinations.
    """
    if type(max_work) is not int or not 1<=max_work<=4096 or type(limit) is not int or not 1<=limit<=32:
        raise ValueError('active_learning_budget')
    cache,model_work=_active_learning_cache(world,max_work)
    budget=[max_work-model_work,model_work];page=[];was_complete=cache['cursor']['complete']
    while len(page)<limit and budget[0]>0 and not cache['cursor']['complete']:
        candidate=_next_active_candidate(world,cache,cache['cursor'],budget)
        if candidate is None:break
        page.append(candidate)
    if page:cache['last_page']=page
    status=_active_discovery_status(cache)
    result={'models':cache['models'],'candidates':page or cache['last_page'],'candidates_generated':len(page),
            'candidates_seen':cache['cursor']['yielded'],'total_candidates':cache['total_candidates'],
            'candidate_page_limit':limit,'work':budget[1],'exhausted':status['pending_discovery'],
            'reused':was_complete and not model_work,'committed':False,**status}
    cache['result']=result
    return deepcopy(result)


def _compatible_active_candidate(prefix,candidate):
    requirements={}
    for member in (*prefix,candidate):
        for source,root in member.get('source_requirements',()):
            if source in requirements and requirements[source]!=root:return False
            requirements[source]=root
    for member in prefix:
        if member['assumption']==candidate['assumption']:return False
        if member['source']==candidate['source']:
            left,right=member['address'],candidate['address']
            if left[:len(right)]==right or right[:len(left)]==left:return False
    return True


def _next_active_batch(world,cache,state,budget):
    """Singletons first, then bounded DFS of coherent subsets, with no powerset."""
    if state['next'] is not None:
        batch=state['next'];state['next']=None;return batch
    while state['phase']!='done':
        if state['phase']=='singletons':
            candidate=_next_active_candidate(world,cache,state['single_cursor'],budget)
            if candidate is not None:return (candidate,)
            if not state['single_cursor']['complete']:return None
            state['phase']='subsets'
            state['frames']=[{'cursor':_active_candidate_cursor(cache),'prefix':(),'limit_probe':False,'pending_candidate':None}]
        if not state['frames']:
            state['phase']='done';return None
        frame=state['frames'][-1]
        candidate=frame['pending_candidate']
        if candidate is None:candidate=_next_active_candidate(world,cache,frame['cursor'],budget)
        if candidate is None:
            if not frame['cursor']['complete']:return None
            state['frames'].pop();continue
        if budget[0]<=0:
            frame['pending_candidate']=candidate;return None
        budget[0]-=1;budget[1]+=1;frame['pending_candidate']=None
        state['compatibility_checks']+=1
        if not _compatible_active_candidate(frame['prefix'],candidate):continue
        if frame['limit_probe']:
            state['joint_size_limit_reached']=True;state['frames'].pop();continue
        selected=(*frame['prefix'],candidate)
        state['frames'].append({'cursor':deepcopy(frame['cursor']),'prefix':selected,
                                'limit_probe':len(selected)==16,'pending_candidate':None})
        if len(selected)>1:return selected
    return None


def restore_active_relational_learning(world, cache):
    """Reattach a compact cursor only to the identical reconstructed branch.

    Attention object identity changes when a parser fork is reconstructed.
    All semantic bytes, seed identity, step and phase must still match.
    The cache contains native terms/cursors/receipts, never a World.
    """
    basis=world.active_attention.interpretation_basis(world)
    previous=cache.get('basis',())
    if cache.get('version')!=3 or previous[1:]!=basis[1:]:return False
    cursors=[cache['cursor']]
    for state in cache['queries'].values():
        cursors.append(state['single_cursor'])
        cursors.extend(frame['cursor'] for frame in state['frames'])
    if any(cursor['basis']!=previous for cursor in cursors):return False
    cache['basis']=basis
    for cursor in cursors:cursor['basis']=basis
    world._active_relational_cache=cache
    return True


def query_active_relational_learning(world, query, *, max_work=4096, _resume_at=None):
    """Continue native use of discovered candidates and coherent subsets.

    Candidate generation, subset traversal and native proof have independent
    bounds. One native proof is dispatched per call. Useful receipts persist;
    neither a guessed sense nor a computed result becomes teaching evidence.
    Parser scheduling may reconstruct an evicted cursor at a prior candidate
    ordinal. It retains the previous proof receipts separately; replay only
    skips deterministic candidate positions and never repeats their proofs.
    """
    from .language import unresolved
    from .concepts import rehearse_consequences
    from .world import Gap
    from math import comb
    if type(max_work) is not int or not 1<=max_work<=16000:raise ValueError('active_query_budget')
    if _resume_at is not None and (type(_resume_at) is not int or _resume_at<0):raise ValueError('active_query_resume')
    if not isinstance(query,(Atom,Form)) or unresolved(query):return None
    cache,model_work=_active_learning_cache(world,512)
    if not cache['sources']:return None
    key=(query,max_work);state=cache['queries'].get(key)
    if state is not None and (state['phase']=='done' or _resume_at is not None and state['attempted']>_resume_at):
        return {**deepcopy(state['result']),**_active_discovery_status(cache),'reused':True,
                'branches_checked_now':0,'discovery_work':model_work,
                'subset_checks_now':0,'candidate_replay_work':0,'candidate_replay_batches_now':0,'resume_pending':False}
    if state is None:
        if len(cache['queries'])>=32:cache['queries'].pop(next(iter(cache['queries'])))
        state={'phase':'singletons','single_cursor':_active_candidate_cursor(cache),'frames':[],'next':None,
               'hits':[],'opposed':[],'failed':[],'hit_count':0,'opposed_count':0,'failed_count':0,
               'checked':0,'attempted':0,'replayed':0,'proof_incomplete':0,'compatibility_checks':0,'joint_size_limit_reached':False}
        cache['queries'][key]=state
    budget=[512-model_work,model_work];checks_before=state['compatibility_checks'];checked_now=0
    replay_start=budget[1];replayed_before=state.get('replayed',0)
    while _resume_at is not None and state['attempted']<_resume_at and budget[0]>0:
        skipped=_next_active_batch(world,cache,state,budget)
        if skipped is None:break
        state['attempted']+=1;state['replayed']+=1
    replay_work=budget[1]-replay_start
    replay_pending=_resume_at is not None and state['attempted']<_resume_at and state['phase']!='done'
    members=None if replay_pending else _next_active_batch(world,cache,state,budget)
    if members is not None:
        assumptions=[member['assumption'] for member in members]
        state['attempted']+=1
        try:
            rehearsal=rehearse_consequences(world,assumptions,[query],max_work=max_work,inspect_dependencies=True)
        except (Gap,ValueError,TypeError,KeyError) as exc:
            state['failed_count']+=1
            if len(state['failed'])<64:state['failed'].append({'sources':[c['source'] for c in members],'reason':str(exc)})
        else:
            state['checked']+=1;checked_now=1;answer=rehearsal['results'][0]
            state['proof_incomplete']+=not answer['search_complete']
            # Singletons have already been available. Keep a joint receipt
            # only when every supplied supposition participates in its proof.
            if answer['assumptions_used'] and len(answer['assumptions_used'])>=len(assumptions):
                receipt=encode(members[0]) if len(members)==1 else {
                    'status':'joint_provisional_hypothesis','members':encode(members),
                    'assumptions':encode(assumptions),'sources':[c['source'] for c in members],
                    'dependencies':list(dict.fromkeys(t for c in members for t in c['dependencies'])),
                    'lexically_resolved':False,'certifies_truth':False}
                row={**receipt,'query':encode(query),'answer':encode(answer),
                     'conditional_proof_verified':answer['proof_verified']}
                definitions={**getattr(world,'reading_reviewed_knowledge',{}),**getattr(world,'reading_reviewed_properties',{}),**getattr(world,'reading_definitions',{})}
                used={marker for member in members for trace in member['trace'].values()
                      for marker in trace.get('interpretation',()) if marker in definitions}
                used.update(marker for trace in answer.get('source_trace',{}).values()
                            for marker in trace.get('interpretation',()) if marker in definitions)
                pending=list(used)
                while pending:
                    parent=definitions[pending.pop()].get('depends_on')
                    if parent in definitions and parent not in used:used.add(parent);pending.append(parent)
                if used:row['lexical_dependencies']={name:encode(definitions[name]) for name in sorted(used)}
                if rehearsal['status']=='conditional_support':
                    state['hit_count']+=1
                    if len(state['hits'])<64:state['hits'].append(row)
                elif rehearsal['status']=='disputed':
                    state['opposed_count']+=1
                    if len(state['opposed'])<64:state['opposed'].append(row)
        # A bounded lookahead records the next batch, or closes a finished
        # traversal, without consuming another native proof allowance.
        state['next']=_next_active_batch(world,cache,state,budget)
    discovery=_active_discovery_status(cache)
    subset_complete=state['phase']=='done' and state['next'] is None
    pending_batches=0
    if not subset_complete:
        count=cache['total_candidates']
        pending_batches=(max(1,sum(comb(count,size) for size in range(1,min(count,16)+1))-state['attempted'])
                         if count is not None else 1)
    within_limit_complete=subset_complete and discovery['discovery_complete']
    joint_complete=within_limit_complete and not state['joint_size_limit_reached']
    result={'status':'disputed_hypothesis' if state['opposed_count'] else 'conditional_support' if state['hit_count'] else 'unresolved',
            'conditional_support':state['hits'],'conditional_opposition':state['opposed'],'failed_branches':state['failed'],
            'conditional_support_count':state['hit_count'],'conditional_opposition_count':state['opposed_count'],
            'receipts_truncated':any(state[name]>64 for name in ('hit_count','opposed_count','failed_count')),
            'branches_checked':state['checked'],'branches_checked_now':checked_now,'max_work_per_branch':max_work,
            'candidate_position':state['attempted'],'candidate_replay_batches':state.get('replayed',0),
            'candidate_replay_batches_now':state.get('replayed',0)-replayed_before,
            'candidate_replay_work':replay_work,'proof_history_complete':not state.get('replayed',0),
            'resume_pending':bool(_resume_at is not None and state['attempted']<=_resume_at and not subset_complete),
            'discovery_work':budget[1],'discovery_max_work':512,'candidates_seen':state['single_cursor']['yielded'],
            'subset_checks_now':state['compatibility_checks']-checks_before,
            'pending_candidate_batches':pending_batches,'pending_batch_count_is_upper_bound':cache['total_candidates'] is not None,
            'subset_search_complete':subset_complete,'joint_search_complete':joint_complete,
            'joint_complete_within_limit':within_limit_complete,'max_joint_assumptions':16,
            'joint_size_limit_reached':state['joint_size_limit_reached'],
            'proof_search_incomplete':bool(state['proof_incomplete']),'pending_proof_contexts':state['proof_incomplete'],
            'proof_resume_supported':False,**discovery,
            'exhausted':not joint_complete or bool(state['proof_incomplete'] or state['failed_count']),
            'reused':False,'support_verified':False,'certifies_truth':False,'committed':False}
    state['result']=deepcopy(result)
    return deepcopy(result)


def rehearse_recursive_relations(world, assumptions, queries, *, max_work=16000):
    """Use the existing native rule engine for recursive hypothetical reuse.

    Re-induce from current source roots so withdrawal invalidates dependents.
    All induced rules remain explicit assumption roots in the proof receipt.
    """
    from .concepts import rehearse_consequences
    learned=recursive_relational_models(world,max_work=4096)
    rules=[m['rule'] for m in learned['models'] if m['rule'] is not None]
    rules=list(dict.fromkeys(rules))
    # Do not silently truncate the original rehearsal API's assumption budget.
    if len(rules)+len(assumptions)>16:raise ValueError('recursive_rehearsal_rule_budget')
    receipt=rehearse_consequences(world,[*assumptions,*rules],queries,max_work=max_work,inspect_dependencies=True)
    return {**receipt,'acquisition':encode(learned),'model_assumption_ids':[
        {'model':m['id'],'assumption':'hypothesis:'+str(len(assumptions)+rules.index(m['rule'])+1),'examples':m['examples']}
        for m in learned['models'] if m['rule'] is not None]}


def observation_branches(world, attention, key, *, limit=16, max_work=512):
    """Materialize bounded, event-local hypotheses from existing model families.

    A branch uses one profile, one family per owned state address, and the
    original reported input or one predecessor branch, never a union of
    possible values. No world projection, state write or teaching input.
    Joint choices within a profile are hypotheses, not demonstrated joint laws.
    The search is lazy and revisable against the current attention results.
    """
    from .transitions import state_value
    from .world import Gap
    if type(limit) is not int or not 1<=limit<=64 or type(max_work) is not int or not 1<=max_work<=16000:
        raise Gap('forecast_branch_budget')
    work=0;gaps=[];memo={}
    def gap(reason,event):
        item={'reason':reason,'event':event}
        if item not in gaps:gaps.append(item)
    def charge(event):
        nonlocal work
        if work>=max_work:
            gap('forecast_branch_work_exhausted',event);return False
        work+=1;return True
    def build(event,depth=0):
        if event in memo:return memo[event]
        if depth>=32:
            gap('forecast_chain_depth',event);return []
        target=attention.targets.get(event);result=attention.results.get(event)
        if not target or target['kind']!='native_observation':
            gap('forecast_not_available',event);return []
        if event in attention.pending or not result:
            gap('forecast_pending_refinement',event);return []
        forecast=result['forecast'];ep=attention.observation_episodes[target['episode']]
        if forecast['status']=='disputed_trigger':
            gap('disputed_trigger',event);return []
        if forecast.get('truncated') or forecast.get('disputed_samples'):
            gap('incomplete_model_evidence',event)
        if forecast.get('possible_interference'):
            gap('unresolved_intervening_evidence',event)
        previous=ep.get('forecast_predecessor')
        if previous is not None:
            parents=build(previous,depth+1)
            if not parents:
                gap('predecessor_unavailable',event);return []
        else:parents=[None]
        if not forecast['models']:
            gap('no_applicable_observation_model',event);return []
        branches=[];ambiguous=set(forecast.get('ambiguous_addresses',()))
        for parent in parents:
            if not charge(event):break
            initial={};input_traces={}
            if parent is None:
                for addr,values in ep['forecast_before'].items():
                    if len(values)==1:
                        initial[addr],traces=next(iter(values.items()));input_traces[addr]=tuple(traces)
            else:
                # The model has no established complete footprint. Do not
                # carry unmodeled pre-state values through an action.
                initial={(r,s):v for r,s,v in parent['states']}
            for profile in forecast['models']:
                if not charge(event):break
                pid=profile['id']
                # Repeated exact action/participants may not arbitrarily switch
                # mathematical families within one assumed trajectory.
                action=(ep['known'],ep['surface'],ep['roles'])
                ledger=parent['model_choices'] if parent else ()
                prior=next((item for item in ledger if item['action']==action),None)
                if prior is not None and prior['profile']!=pid:continue
                inherited=prior['families'] if prior is not None else ()
                family_map={(role,slot):effect for role,slot,effect in inherited}
                options=[];open_rows=[];incompatible=False
                for row in decode(profile['outcomes']):
                    role,slot=row['role'],row['dimension'];ref=ep['roles'][role];addr=(ref,slot);choices=[]
                    if not charge(event):break
                    if (addr in initial and (role,slot) not in ambiguous and row['all_paired_samples']
                            and profile['paired_samples']==profile['sample_count']
                            and not forecast.get('truncated') and not forecast.get('disputed_samples')):
                        attempted=0
                        for effect in row['alternatives']:
                            if not charge(event):break
                            if (role,slot) in family_map and family_map[role,slot]!=effect:continue
                            attempted+=1
                            try:v=state_value(world.seed,slot,observational_value(effect,initial[addr]))
                            except (Gap,ValueError,TypeError,ArithmeticError):continue
                            choices.append((ref,slot,v,role,effect))
                        if attempted and not choices:incompatible=True
                    if choices:options.append(choices)
                    else:open_rows.append((ref,slot))
                if work>=max_work and any(g['reason']=='forecast_branch_work_exhausted' for g in gaps):break
                if incompatible:
                    gap('incompatible_forecast_model',event);continue
                if not options:
                    gap('unresolved_forecast_inputs_or_effects',event);continue
                # Product is lazy and bounded, not a global interpretation tree.
                from itertools import product
                for combination in product(*options):
                    if len(branches)>=limit:
                        gap('forecast_branch_limit',event);break
                    if not charge(event):break
                    states=tuple((r,s,v) for r,s,v,_,_ in combination)
                    families=tuple((role,s,effect) for _,s,_,role,effect in combination)
                    used={(r,s) for r,s,_ in states}
                    deps=tuple(dict.fromkeys((*(parent['dependencies'] if parent else ()),ep['trace'],*profile['dependencies'],*forecast.get('possible_interference',()),
                                             *(t for addr,ts in input_traces.items() if addr in used for t in ts))))
                    ancestry=(*parent['ancestry'],parent['id']) if parent else ()
                    observation=[]
                    for r,s,v in states:
                        reports=ep['after'].get((r,s),{})
                        if reports:observation.append({'subject':r,'dimension':s,'predicted':v,'reported':tuple(reports),
                            'status':'matches' if len(reports)==1 and v in reports else 'differs' if len(reports)==1 else 'ambiguous',
                            'traces':tuple(dict.fromkeys(t for ts in reports.values() for t in ts))})
                    # Keep the same family choice even across an intervening
                    # modeled interaction in this trajectory. Partial choices
                    # retain earlier selections for temporarily open addresses.
                    retained={(role,slot):effect for role,slot,effect in inherited}
                    retained.update({(role,slot):effect for role,slot,effect in families})
                    chosen={'action':action,'profile':pid,'families':tuple((role,slot,effect) for (role,slot),effect in sorted(retained.items()))}
                    model_choices=tuple(item for item in ledger if item['action']!=action)+(chosen,)
                    branch={'event':event,'trace':ep['trace'],'source_step':ep['step'],'profile':pid,
                        'action':action,'ancestry':ancestry,'model_choices':model_choices,
                        'initial':tuple((r,s,v) for (r,s),v in sorted(initial.items(),key=repr) if (r,s) in used),
                        'states':states,'families':families,'open_addresses':tuple(open_rows),
                        'dependencies':deps,'observed_comparison':observation,
                        'status':'partial_hypothesis' if open_rows else 'hypothetical_next_state'}
                    # Later observations evaluate but do not alter an earlier
                    # forecast identity or count as its original premises.
                    branch['id']=digest({k:v for k,v in branch.items() if k!='observed_comparison'})
                    branches.append(branch)
                if any(g['reason']=='forecast_branch_limit' and g['event']==event for g in gaps):break
                if work>=max_work:
                    # A final successful charged step may be the last one;
                    # leave completeness conservative at a hard stop.
                    gap('forecast_branch_work_exhausted',event);break
            if any(g['reason']=='forecast_branch_limit' and g['event']==event for g in gaps):break
            if work>=max_work:break
        if not branches:gap('no_composable_forecast_branch',event)
        memo[event]=branches
        return branches
    branches=build(key)
    return {'event':key,'branches':branches,'gaps':gaps,'work':work,
            'search_complete':not gaps,'complete':False,'support_verified':False,
            'actual_occurrence':False,'committed':False,
            'scope':'event-local assumed outcome; no causal law or complete footprint'}
