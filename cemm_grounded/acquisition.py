"""Reviewed acquisition of new native frames from repeated, explicit state contrasts.
Only a bounded, role-aligned assignment profile is induced. The same effect
interpreter executes the result; co-occurrence alone never admits a rule.
"""
from .model import Atom, Form, Ref, decode, encode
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


def regular_gerund(surface):
    """Unambiguous regular participle of a reviewed base, not a guessed sense.

    Stress-dependent consonant doubling still needs explicit evidence, just
    like the corresponding past forms in regular_forms().
    """
    if not surface.isalpha():return None
    if surface.endswith('ie'):return surface[:-2]+'ying'
    if surface.endswith('e') and not surface.endswith(('ee','ye','oe')):return surface[:-1]+'ing'
    if re.search(r'[^aeiou][aeiou][bcdfghjklmnpqrstvwxyz]$',surface) and not surface.endswith(('w','x','y')):return None
    return surface+'ing'


def surface_tense(world,surface):
    """Reviewed tense survives while its base interaction is unresolved."""
    return world.seed.get('surface_paradigms',{}).get(surface,{}).get('tense')


def surface_relation(world,left,right,*,extended=True):
    """Evidence for aligning two surfaces, never an action-meaning assertion."""
    if left==right:return {'relation':'exact_surface','evidence':[],'reviewed':True}
    def base(word):
        evidence=[];seen=set()
        while word not in seen:
            seen.add(word);row=world.seed.get('surface_paradigms',{}).get(word)
            if row is None:break
            evidence.append(row['id']);word=row['base']
        return word,evidence
    a,ea=base(left);b,eb=base(right);evidence=list(dict.fromkeys(ea+eb))
    if a==b and evidence:return {'relation':'reviewed_paradigm','evidence':evidence,'reviewed':True}
    from .concepts import related_action_forms
    relation=related_action_forms(a,b,extended=extended)
    return {'relation':relation,'evidence':evidence,'reviewed':False} if relation else None


def construction_targets(result):
    """Expose failed known-word composition through existing source contracts.

    Targets request evidence; they neither choose a valency nor make a failed
    role assignment true. Successful lexical roots do not create new needs.
    """
    from .reasoning import free_vars
    from .transitions import role_shape
    world=result.get('consensus',{}).get('working_world',result.get('native_world'))
    def constructed(node,bound=frozenset()):
        if isinstance(node,Form):
            local=bound|{node.var} if node.var is not None else bound
            for child in node.args:yield from constructed(child,local)
        elif isinstance(node,Atom):
            spec=world.seed['frames'].get(node.predicate) if world else None
            if (spec and role_shape(spec,dict(node.roles)) and not free_vars(node)-bound
                    and not any(isinstance(v,Atom) and v.predicate=='unresolved_fragment' for _,v in node.roles)):
                yield node.predicate
            for _,child in node.roles:yield from constructed(child,bound)
    targets={}
    for unit in result['units']:
        activation=unit.get('source_activation',{})
        owners=[a for a in unit['alternatives'] if a['provider']=='native_graph' and not a.get('scope_open')]
        roots=[(owner,list(constructed(decode(owner['content'])))) for owner in owners]
        anchors={}
        for contract in activation.get('open_contracts',()):
            span=tuple(contract['span']);surface=unit['text'][span[0]:span[1]].casefold()
            frames=anchors.setdefault(span,set());frames.add(contract['frame'])
            if world:frames.update(spec['relation'] for spec in world.seed.get('complement_operators',{}).values() if surface in spec['forms'])
        for contract in activation.get('open_contracts',()):
            start,end=contract['span'];surface=unit['text'][start:end].casefold();frame=contract['frame']
            if any(any(a<=start and end<=b for a,b in owner.get('selected',()))
                   and owner.get('lexical') and not any(a<end and start<b for a,b in owner.get('deferred',())) for owner in owners):continue
            frames=anchors[start,end]
            # Whole-root deferral is not a failure of a completed sibling's
            # constructor. A unique native anchor can discharge its own role
            # contract; repeated anchors stay open without explicit ownership.
            if (sum(bool(frames&other) for other in anchors.values())==1
                    and any(sum(predicate in frames for predicate in predicates)==1
                            and any(a<=start and end<=b for a,b in owner.get('selected',())) for owner,predicates in roots)):
                continue
            key=(surface,frame)
            target=targets.setdefault(key,{'kind':'construction','surface':surface,'frame':frame,
                'question':f'What participants and complement structure does {surface} take here?',
                'sources':[],'requirements':[]})
            target['sources'].append({'unit':unit['index'],'text':unit['text'],'meaning':None,
                'span':[start,end],'reasons':[g['reason'] for g in unit['gaps']]})
            for role,domain in contract['roles'].items():
                requirement={'role':role,'expected':domain['requires']}
                if requirement not in target['requirements']:target['requirements'].append(requirement)
    return list(targets.values())


def definition_entries(seed, lessons, declaration):
    """Resolve one reviewed lexical definition against the active meaning table.
    None means the target is still ungrounded; conflicts never overwrite forms.
    """
    from .world import Gap
    surface, known, infinitive = (declaration[k] for k in ('surface','known','infinitive'))
    bindings={f:n for n,s in seed['frames'].items() for f in s['forms']}
    # A reviewed phrase may refer to an existing predicate phrase. Do not
    # synthesize inflected multiword forms or silently lose lexical parameters.
    target=seed.get('predicate_phrases',{}).get(known,known)
    frame=bindings.get(target)
    if frame is None:return None
    if ' ' in surface:
        if not declaration.get('external_source') or not infinitive or target not in {seed['frames'][frame]['forms'][0],*seed.get('imperative_aliases',())}:raise Gap('phrase_definition_requires_base_action')
        if any(p==surface or p.startswith(surface+' ') or surface.startswith(p+' ') for p in seed.get('predicate_phrases',{})):
            if seed.get('predicate_phrases',{}).get(surface)==target:return []
            raise Gap('conflicting_predicate_phrase')
        if surface.split()[0] in bindings:raise Gap('phrase_shadows_existing_action')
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
    if declaration.get('tense')=='past':
        # A reviewed paradigm binds one exact past form, not a new sense,
        # guessed regular derivatives, or a new native operation.
        if known in seed['completed_forms'] and known not in seed.get('same_form_tenses',()):raise Gap('past_tense_target_not_base')
        forms=[(surface,True)]
    elif known in seed['completed_forms']:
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
    if len(forms)>1:
        gerund=regular_gerund(surface)
        if gerund and gerund not in bindings:
            previous=seed.get('gerunds',{}).get(gerund)
            if previous is not None and previous!=surface:raise Gap('conflicting_gerund_meaning')
            if previous is None:
                entries.append({'surface':gerund,'frame':frame,'completed':False,'gerund_base':surface,
                    'id':declaration['id'],'depends_on':dependency,'evidence':declaration['text']})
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


def contrast_alternatives(pairs, timed_pairs=()):
    """Shared candidate algebra for observed native state contrasts.

    All surviving families remain hypotheses, not inferred action contracts.
    """
    from .model import Number
    from .quantities import calculate
    choices=[]
    if len({b for _,b in pairs})==1:choices.append({'op':'assign','value':pairs[0][1]})
    if all(type(a) is bool and type(b) is bool and a!=b for a,b in pairs):choices.append({'op':'invert'})
    if all(isinstance(a,Number) and isinstance(b,Number) for a,b in pairs):
        try:
            deltas={calculate('sub',b,a) for a,b in pairs}
            if len(deltas)==1:choices.append({'op':'add','value':next(iter(deltas))})
            ratios={calculate('div',b,a) for a,b in pairs if a.value}
            if len(ratios)==1 and all(calculate('mul',a,next(iter(ratios)))==b for a,b in pairs):choices.append({'op':'mul','value':next(iter(ratios))})
        except (ValueError,ArithmeticError):pass
    if timed_pairs and all(isinstance(a,Number) and isinstance(b,Number) for a,b in pairs):
        try:
            rates={calculate('div',calculate('sub',b,a),d) for a,b,d in timed_pairs}
            if len(rates)==1:choices.append({'op':'rate','value':next(iter(rates))})
        except (ValueError,ArithmeticError):pass
    return choices


def observational_models(world,surface):
    """Induce partial, noncausal transition hypotheses from source state contrasts."""
    from collections import defaultdict
    from .model import Number
    from .quantities import calculate
    groups=defaultdict(list)
    for sample in observation_samples(world,surface):groups[(tuple(sorted(sample['types'].items())),sample['duration'] is not None)].append(sample)
    profiles=[]
    for (key,timed),samples in groups.items():
        usable=[s for s in samples if s['rows']]
        if not usable:continue
        independent=any(set(a['participants'].values()).isdisjoint(b['participants'].values()) for i,a in enumerate(usable) for b in usable[i+1:])
        addresses=set.union(*(set(s['rows']) for s in usable));outcomes=[];effects=[]
        for role,slot in sorted(addresses):
            address=(role,slot);pairs=[s['rows'][address][:2] for s in usable if address in s['rows']]
            if not any(a!=b for a,b in pairs):continue
            choices=contrast_alternatives(pairs, [(s['rows'][address][0],s['rows'][address][1],s['duration'])
                for s in usable if address in s['rows']] if timed else ())
            covered=len(pairs)==len(usable)
            outcomes.append({'role':role,'dimension':slot,'observations':len(pairs),'all_paired_samples':covered,'alternatives':choices})
            if covered and len(choices)==1:effects.append({'role':role,'dimension':slot,**choices[0]})
        if not outcomes:continue
        ready=independent and len(usable)==len(samples) and len(effects)==len(outcomes) and all(s['complete_window'] for s in usable) and not any(s['ambiguous_window'] for s in samples)
        receipts=[{'action_trace':s['trace'],'participants':encode(s['participants']),'complete_window':s['complete_window'],'ambiguous_window':s['ambiguous_window'],
                   'observations':[{'role':r,'dimension':d,'before':encode(a),'after':encode(b),'before_traces':list(ta),'after_traces':list(tb)} for (r,d),(a,b,ta,tb) in sorted(s['rows'].items())],
                   'source_trace':world.explain_trace(s['dependencies']),**({'duration':encode(s['duration'])} if timed else {})} for s in samples]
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
